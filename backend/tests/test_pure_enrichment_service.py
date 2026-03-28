from __future__ import annotations

import pytest
import httpx

from app.core.config import Settings
from app.models.domain import SourceResult
from app.schemas.pure import (
    PureEnrichmentDryRunRequest,
    PureMatchedEntity,
    PureSelectedFullTextCandidate,
    PureSelectedIdentifier,
    PureSelectedOrganization,
    PureSelectedPerson,
)
from app.services import pure_enrichment
from app.services.pure_enrichment import PureEnrichmentService

pytestmark = [pytest.mark.pure, pytest.mark.integration]


@pytest.mark.asyncio
async def test_pure_dry_run_skips_person_without_identifier(monkeypatch: pytest.MonkeyPatch) -> None:
    service = PureEnrichmentService(Settings())

    async def fake_fetch(_doi, _client, _settings, context=None) -> SourceResult:  # noqa: ANN001
        return SourceResult(
            source="pure",
            source_category="comparison",
            status="success",
            raw={"items": [{"title": {"value": "Example"}}]},
        )

    async def fake_global(*_args, **_kwargs):  # noqa: ANN001
        return None

    monkeypatch.setattr(service.connector, "fetch", fake_fetch)
    monkeypatch.setattr(pure_enrichment, "_find_global_entity_match", fake_global)
    request = PureEnrichmentDryRunRequest(
        doi="10.1000/example",
        persons=[PureSelectedPerson(name="No Id Person", identifiers=[], sources=["crossref"])],
    )

    result = await service.dry_run(request)

    assert result.accepted_persons == 0
    assert len(result.skipped) == 1
    assert result.skipped[0].reason == "missing_identifier"


@pytest.mark.asyncio
async def test_pure_dry_run_accepts_person_with_matching_orcid(monkeypatch: pytest.MonkeyPatch) -> None:
    service = PureEnrichmentService(Settings())

    async def fake_fetch(_doi, _client, _settings, context=None) -> SourceResult:  # noqa: ANN001
        return SourceResult(
            source="pure",
            source_category="comparison",
            status="success",
            raw={
                "items": [
                    {
                        "contributors": [
                            {
                                "name": "Jane Doe",
                                "orcid": "0000-0001-1111-2222",
                            }
                        ]
                    }
                ]
            },
        )

    async def fake_global(*_args, **_kwargs):  # noqa: ANN001
        return None

    monkeypatch.setattr(service.connector, "fetch", fake_fetch)
    monkeypatch.setattr(pure_enrichment, "_find_global_entity_match", fake_global)
    request = PureEnrichmentDryRunRequest(
        doi="10.1000/example",
        persons=[
            PureSelectedPerson(
                name="Jane Doe",
                identifiers=[PureSelectedIdentifier(type="orcid", value="0000-0001-1111-2222")],
                sources=["openalex", "orcid"],
            )
        ],
        organizations=[
            PureSelectedOrganization(
                name="Missing Org",
                identifiers=[PureSelectedIdentifier(type="ror", value="03yrm5c26")],
                sources=["ror"],
            )
        ],
    )

    result = await service.dry_run(request)

    assert result.accepted_persons == 1
    assert result.payload.persons[0].matched_on == "orcid"
    assert result.accepted_organizations == 0
    assert any(item.reason == "not_found_in_pure" and item.entity_type == "organization" for item in result.skipped)


def test_apply_publication_updates_sets_supported_fields() -> None:
    record = {
        "title": {"value": "Old"},
        "publicationStatuses": [{"current": True, "publicationDate": {"year": 2024}}],
    }
    changed: list[str] = []
    warnings: list[str] = []
    updated = pure_enrichment._apply_publication_updates(
        record,
        {"title": "New title", "published_year": "2025", "unknown_field": "x"},
        changed,
        warnings,
    )
    assert updated["title"]["value"] == "New title"
    assert updated["publicationStatuses"][0]["publicationDate"]["year"] == 2025
    assert "title" in changed
    assert "published_year" in changed
    assert any("unknown_field" in warning for warning in warnings)


def test_apply_publication_updates_maps_journal_oa_and_license() -> None:
    record = {
        "journalAssociation": {"title": {"title": "Old Journal"}},
        "electronicVersions": [
            {
                "typeDiscriminator": "DoiElectronicVersion",
                "accessType": {"uri": "/dk/atira/pure/core/openaccesspermission/unknown", "term": {"en_GB": "Unknown / No information"}},
                "licenseType": {"term": {"en_GB": "Other"}},
            }
        ],
    }
    changed: list[str] = []
    warnings: list[str] = []
    updated = pure_enrichment._apply_publication_updates(
        record,
        {"journal": "Journal of Occupational Rehabilitation", "open_access_status": "open", "license": "CC BY"},
        changed,
        warnings,
    )
    assert updated["journalAssociation"]["title"]["title"] == "Journal of Occupational Rehabilitation"
    assert updated["electronicVersions"][0]["accessType"]["uri"] == "/dk/atira/pure/core/openaccesspermission/open"
    assert updated["electronicVersions"][0]["licenseType"]["uri"] == "/dk/atira/pure/core/document/licenses/cc_by"
    assert "journal" in changed
    assert "open_access_status" in changed
    assert "license" in changed


def test_apply_publication_updates_maps_keywords_subjects_and_language() -> None:
    record = {
        "keywordGroups": [
            {
                "typeDiscriminator": "FreeKeywordsKeywordGroup",
                "logicalName": "keywordContainers",
                "keywords": [{"locale": "en_GB", "freeKeywords": ["existing"]}],
            }
        ]
    }
    changed: list[str] = []
    warnings: list[str] = []
    updated = pure_enrichment._apply_publication_updates(
        record,
        {"keywords": "new1, new2", "subjects": "new2, new3", "language": "english"},
        changed,
        warnings,
    )
    bucket = updated["keywordGroups"][0]["keywords"][0]["freeKeywords"]
    assert "existing" in bucket
    assert "new1" in bucket
    assert "new3" in bucket
    assert updated["language"]["uri"] == "/dk/atira/pure/core/languages/en_GB"
    assert "keywords" in changed
    assert "subjects" in changed
    assert "language" in changed


def test_apply_contributor_updates_adds_internal_person_once() -> None:
    record = {
        "contributors": [
            {
                "typeDiscriminator": "InternalContributorAssociation",
                "person": {"uuid": "person-1"},
                "role": {"uri": "/dk/atira/pure/researchoutput/roles/contributiontojournal/author", "term": {"en_GB": "Author"}},
            }
        ]
    }
    additions = pure_enrichment._apply_contributor_updates(
        record,
        [
            PureMatchedEntity(
                name="Jane Doe",
                match_kind="internal_person",
                matched_on="search",
                matched_value="jane",
                entity_uuid="person-1",
                entity_system_name="Person",
            ),
            PureMatchedEntity(
                name="John Roe",
                match_kind="internal_person",
                matched_on="search",
                matched_value="john",
                entity_uuid="person-2",
                entity_system_name="Person",
            ),
        ],
    )
    assert additions == 1
    assert len(record["contributors"]) == 2


def test_find_match_accepts_initial_vs_full_first_name_when_id_exists() -> None:
    references = [{"kind": "internal_person", "name": "K. Siteur", "id:uuid": "person-uuid"}]
    identifiers = [PureSelectedIdentifier(type="openalex_author", value="A5085984727")]
    match = pure_enrichment._find_match("Koen Siteur", identifiers, references)
    assert match is not None
    assert match["matched_on"] == "name"
    assert match["entity_uuid"] == "person-uuid"


def test_apply_identifier_updates_adds_new_and_dedupes() -> None:
    record = {
        "identifiers": [
            {"typeDiscriminator": "Id", "idSource": "DOI", "value": "10.1000/example"}
        ]
    }
    additions = pure_enrichment._apply_identifier_updates(
        record,
        [
            PureSelectedIdentifier(type="doi", value="10.1000/example"),
            PureSelectedIdentifier(type="pmid", value="12345"),
        ],
    )
    assert additions == 1
    assert len(record["identifiers"]) == 2
    assert any(item.get("idSource") == "PMID" for item in record["identifiers"])


def test_sanitize_full_text_candidates_only_keeps_open_or_likely_open() -> None:
    skipped = []
    accepted = pure_enrichment._sanitize_full_text_candidates(
        [
            PureSelectedFullTextCandidate(
                url="https://doi.org/10.1000/example",
                source="unpaywall",
                access_status="open",
                sources=["unpaywall"],
            ),
            PureSelectedFullTextCandidate(
                url="https://example.org/b.pdf",
                source="crossref",
                access_status="unknown",
                sources=["crossref"],
            ),
        ],
        skipped,
    )
    assert len(accepted) == 1
    assert accepted[0].url == "https://doi.org/10.1000/example"
    assert len(skipped) == 1
    assert skipped[0].entity_type == "full_text"


def test_apply_full_text_candidate_updates_dedupes_by_url() -> None:
    record = {
        "electronicVersions": [
            {
                "typeDiscriminator": "DoiElectronicVersion",
                "doi": "10.1000/paper",
            }
        ]
    }
    additions = pure_enrichment._apply_full_text_candidate_updates(
        record,
        [
            PureSelectedFullTextCandidate(
                url="https://doi.org/10.1000/paper",
                source="unpaywall",
                access_status="open",
                sources=["unpaywall"],
            ),
            PureSelectedFullTextCandidate(
                url="https://doi.org/10.1000/paper2",
                source="europepmc",
                access_status="likely_open",
                sources=["europepmc"],
            ),
        ],
    )
    assert additions == 1
    assert len(record["electronicVersions"]) == 2
    assert record["electronicVersions"][1]["doi"] == "10.1000/paper2"


def test_sanitize_full_text_candidates_skips_non_doi_links() -> None:
    skipped = []
    accepted = pure_enrichment._sanitize_full_text_candidates(
        [
            PureSelectedFullTextCandidate(
                url="https://example.org/paper.pdf",
                source="unpaywall",
                access_status="open",
                sources=["unpaywall"],
            )
        ],
        skipped,
    )
    assert accepted == []
    assert len(skipped) == 1
    assert skipped[0].reason == "unsupported_link_format"


def test_pick_attachable_pdf_candidates_prefers_open_pdf() -> None:
    skipped = []
    selected = pure_enrichment._pick_attachable_pdf_candidates(
        [
            PureSelectedFullTextCandidate(
                url="https://example.org/landing",
                source="unpaywall",
                access_status="open",
                link_type="landing_page",
                sources=["unpaywall"],
            ),
            PureSelectedFullTextCandidate(
                url="https://example.org/paper.pdf",
                source="europepmc",
                access_status="open",
                link_type="pdf",
                sources=["europepmc"],
            ),
        ],
        skipped,
    )
    assert len(selected) == 1
    assert selected[0].url == "https://example.org/paper.pdf"
    assert any(item.reason == "risky_pdf_candidate" for item in skipped)


def test_pick_attachable_pdf_candidates_can_include_weak_when_requested() -> None:
    skipped = []
    selected = pure_enrichment._pick_attachable_pdf_candidates(
        [
            PureSelectedFullTextCandidate(
                url="https://example.org/doi/10.1000/example",
                source="crossref",
                access_status="open",
                link_type="landing_page",
                sources=["crossref"],
            )
        ],
        skipped,
        include_weak=True,
    )
    assert len(selected) == 1
    assert selected[0].url == "https://example.org/doi/10.1000/example"
    assert skipped == []


def test_score_pdf_candidate_classifies_direct_vs_weak() -> None:
    direct_quality, direct_score = pure_enrichment._score_pdf_candidate(
        PureSelectedFullTextCandidate(
            url="https://repo.example.org/files/paper.pdf",
            source="core",
            link_type="pdf",
            format="pdf",
            access_status="open",
            sources=["core"],
        )
    )
    weak_quality, weak_score = pure_enrichment._score_pdf_candidate(
        PureSelectedFullTextCandidate(
            url="https://publisher.example.org/doi/10.1000/example",
            source="crossref",
            link_type="landing_page",
            format="html",
            access_status="open",
            sources=["crossref"],
        )
    )
    assert direct_quality == "direct"
    assert weak_quality == "weak"
    assert direct_score > weak_score


@pytest.mark.asyncio
async def test_preflight_pdf_candidate_rejects_html_content_type() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "HEAD"
        return httpx.Response(
            status_code=200,
            headers={"content-type": "text/html; charset=utf-8"},
        )

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        result = await pure_enrichment._preflight_pdf_candidate(client, "https://example.org/landing")

    assert result.ok is False
    assert "HTML" in result.detail


def test_infer_pdf_filename_from_content_disposition() -> None:
    filename = pure_enrichment._infer_pdf_filename(
        "https://example.org/file",
        'attachment; filename="my-paper.pdf"',
    )
    assert filename == "my-paper.pdf"
