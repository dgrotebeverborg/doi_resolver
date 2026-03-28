from __future__ import annotations

import os

import pytest

from app.core.config import Settings
from app.services.resolver import ResolverService
from tests.doi_catalog import DOI_CASES, MINIMAL_TEST_SET


RUN_LIVE = os.getenv("RUN_LIVE_DOI_TESTS") == "1"
LIVE_DOIS = os.getenv("LIVE_DOI_SET", "minimal").strip().lower()

pytestmark = [pytest.mark.live_doi, pytest.mark.slow, pytest.mark.integration]


def _selected_cases() -> list[dict[str, str]]:
    if LIVE_DOIS == "all":
        return DOI_CASES
    return [case for case in DOI_CASES if case["doi"] in MINIMAL_TEST_SET]


@pytest.mark.skipif(not RUN_LIVE, reason="Set RUN_LIVE_DOI_TESTS=1 to run live DOI integration tests.")
@pytest.mark.asyncio
@pytest.mark.parametrize("case", _selected_cases(), ids=[case["name"] for case in _selected_cases()])
async def test_live_catalog_resolve(case: dict[str, str]) -> None:
    settings = Settings(
        enabled_sources=["crossref", "openalex", "unpaywall", "datacite"],
        retry_attempts=1,
        retry_backoff_seconds=0.1,
        request_timeout_seconds=15.0,
    )
    service = ResolverService(settings)

    result = await service.resolve(case["doi"])

    assert result.normalized_doi == case["doi"].lower()
    assert result.source_results
    assert result.comparison.fields
    assert result.publication is not None or result.errors
