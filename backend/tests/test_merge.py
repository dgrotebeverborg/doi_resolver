from app.core.config import Settings
from app.models.domain import Identifier, Organization, Person, Publication, ProvenanceEntry, SourceResult
from app.services.merge import merge_source_results


def test_merge_prefers_majority_value() -> None:
    settings = Settings(source_priority=["crossref", "openalex", "unpaywall"])
    source_results = [
        SourceResult(
            source="crossref",
            status="success",
            publication=Publication(title="Shared Title", published_year=2022),
        ),
        SourceResult(
            source="openalex",
            status="success",
            publication=Publication(title="Shared Title", published_year=2022),
        ),
        SourceResult(
            source="unpaywall",
            status="success",
            publication=Publication(title="Different Title", published_year=2021),
        ),
    ]

    merged_publication, _, _, _, comparison = merge_source_results(source_results, settings)
    assert merged_publication is not None
    assert merged_publication.title == "Shared Title"
    title_field = next(field for field in comparison.fields if field.field == "title")
    assert title_field.status == "conflict"
    assert title_field.merged_value == "Shared Title"


def test_merge_detects_close_match_for_title_variants() -> None:
    settings = Settings(source_priority=["crossref", "openalex", "unpaywall"])
    source_results = [
        SourceResult(
            source="crossref",
            status="success",
            publication=Publication(title="Regional rebound effects in spatial general equilibrium"),
        ),
        SourceResult(
            source="openalex",
            status="success",
            publication=Publication(title="Regional rebound effect in spatial general equilibrium"),
        ),
    ]

    _, _, _, _, comparison = merge_source_results(source_results, settings)
    title_field = next(field for field in comparison.fields if field.field == "title")
    assert title_field.status == "close_match"


def test_merge_links_organizations_to_authors_and_preserves_variants() -> None:
    settings = Settings(source_priority=["crossref", "openalex", "unpaywall"])
    source_results = [
        SourceResult(
            source="crossref",
            status="success",
            publication=Publication(title="Test"),
            authors=[
                Person(
                    full_name="Ada Lovelace",
                    affiliations=["Joint Research Center"],
                    provenance=[ProvenanceEntry(source="crossref", field="author", value="Ada Lovelace")],
                )
            ],
            organizations=[
                Organization(
                    name="Joint Research Center",
                    provenance=[ProvenanceEntry(source="crossref", field="organization", value="Joint Research Center")],
                )
            ],
        ),
        SourceResult(
            source="openalex",
            status="success",
            publication=Publication(title="Test"),
            authors=[
                Person(
                    full_name="Ada Lovelace",
                    affiliations=["JRC"],
                    identifiers=[Identifier(type="orcid", value="0000-0000-0000-0001")],
                    provenance=[ProvenanceEntry(source="openalex", field="author", value="Ada Lovelace")],
                )
            ],
            organizations=[
                Organization(
                    name="JRC",
                    provenance=[ProvenanceEntry(source="openalex", field="organization", value="JRC")],
                )
            ],
        ),
    ]

    _, authors, organizations, _, _ = merge_source_results(source_results, settings)
    assert len(authors) == 1
    assert len(organizations) == 1
    assert organizations[0].linked_authors == ["Ada Lovelace"]
    assert set(organizations[0].name_variants) == {"JRC", "Joint Research Center"}


def test_merge_person_signature_handles_titles_and_reordered_tokens() -> None:
    settings = Settings(source_priority=["crossref", "openalex", "unpaywall"])
    source_results = [
        SourceResult(
            source="crossref",
            status="success",
            publication=Publication(title="Test"),
            authors=[
                Person(
                    full_name="Dr Harp Dylan",
                    provenance=[ProvenanceEntry(source="crossref", field="author", value="Dr Harp Dylan")],
                )
            ],
        ),
        SourceResult(
            source="datacite",
            status="success",
            publication=Publication(title="Test"),
            authors=[
                Person(
                    full_name="Harp Dylan",
                    provenance=[ProvenanceEntry(source="datacite", field="creator", value="Harp Dylan")],
                )
            ],
        ),
    ]

    _, authors, _, _, _ = merge_source_results(source_results, settings)
    assert len(authors) == 1
    assert set(authors[0].name_variants) == {"Dr Harp Dylan", "Harp Dylan"}
