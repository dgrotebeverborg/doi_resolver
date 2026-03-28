from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.core.config import Settings
from tests.catalog_stub import build_stub_resolver
from tests.doi_catalog import DOI_CASES

pytestmark = [pytest.mark.regression]


SNAPSHOT_FILE = Path(__file__).parent / "snapshots" / "catalog_expected.json"


@pytest.mark.asyncio
@pytest.mark.parametrize("case", DOI_CASES, ids=[case["name"] for case in DOI_CASES])
async def test_catalog_snapshot(case: dict[str, str]) -> None:
    expected = json.loads(SNAPSHOT_FILE.read_text(encoding="utf-8"))
    settings = Settings(enabled_sources=["crossref", "openalex", "unpaywall", "datacite"])
    service = build_stub_resolver(settings, case["category"])

    result = await service.resolve(case["doi"])
    conflict_fields = sorted([field.field for field in result.comparison.fields if field.status in {"conflict", "close_match"}])
    actual = {
        "normalized_doi": result.normalized_doi,
        "publication_type": result.publication.publication_type if result.publication else None,
        "record_status": result.publication.record_status if result.publication else None,
        "is_retracted": result.publication.is_retracted if result.publication else None,
        "related_identifier_count": len(result.publication.related_identifiers) if result.publication else 0,
        "source_statuses": {item.source: item.status for item in result.source_results},
        "conflict_fields": conflict_fields,
        "author_count": len(result.authors),
        "organization_count": len(result.organizations),
        "identifier_count": len(result.identifiers),
    }

    assert actual == expected[case["name"]]
