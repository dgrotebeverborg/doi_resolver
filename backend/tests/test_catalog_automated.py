from __future__ import annotations

import pytest

from app.core.config import Settings
from app.utils.doi import normalize_doi
from tests.catalog_stub import build_stub_resolver
from tests.doi_catalog import DOI_CASES


@pytest.mark.parametrize("case", DOI_CASES, ids=[case["name"] for case in DOI_CASES])
def test_catalog_dois_normalize(case: dict[str, str]) -> None:
    assert normalize_doi(case["doi"]) == case["doi"].lower()
    assert normalize_doi(f"https://doi.org/{case['doi']}") == case["doi"].lower()


@pytest.mark.asyncio
@pytest.mark.parametrize("case", DOI_CASES, ids=[case["name"] for case in DOI_CASES])
async def test_catalog_cases_through_resolver_with_stub_connectors(case: dict[str, str]) -> None:
    settings = Settings(enabled_sources=["crossref", "openalex", "unpaywall", "datacite"])
    service = build_stub_resolver(settings, case["category"])

    result = await service.resolve(case["doi"])

    assert result.normalized_doi == case["doi"].lower()
    assert len(result.source_results) == 4
    assert result.comparison.fields
    assert result.publication is not None
    assert isinstance(result.identifiers, list)
    assert isinstance(result.authors, list)
    assert isinstance(result.organizations, list)
    assert result.errors == []

    if case["category"] == "preprint":
        assert (result.publication.publication_type or "").lower() == "preprint"
    if case["category"] == "software_dataset":
        assert (result.publication.publication_type or "").lower() in {"software", "dataset"}
    if case["category"] == "retraction":
        assert any(field.status in {"conflict", "close_match"} for field in result.comparison.fields)
        assert result.publication.is_retracted is True
