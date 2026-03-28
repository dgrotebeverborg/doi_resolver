from __future__ import annotations

import pytest

from app.core.config import Settings
from app.models.domain import CitationRecord, FullTextCandidate, Publication, SourceResult
from app.services.resolver import ResolverService
from app.sources.types import SourceCategory

pytestmark = [pytest.mark.integration]


class _RecorderConnector:
    def __init__(self, source_name: str, source_category: SourceCategory):
        self.source_name = source_name
        self.source_category = source_category
        self.calls = 0

    async def fetch(self, doi: str, client, settings: Settings, context: dict | None = None) -> SourceResult:
        self.calls += 1
        publication = Publication(title=f"{self.source_name} title") if self.source_category == SourceCategory.comparison else None
        citations = [CitationRecord(source=self.source_name, doi="10.2000/citing")] if self.source_category == SourceCategory.citation else []
        full_text_candidates = [FullTextCandidate(id=f"{self.source_name}:1", source=self.source_name, url="https://example.org/fulltext", link_type="pdf", access_status="open")] if self.source_category == SourceCategory.fulltext else []
        return SourceResult(
            source=self.source_name,
            source_category=self.source_category.value,
            status="success",
            publication=publication,
            citations=citations,
            full_text_candidates=full_text_candidates,
        )


@pytest.mark.asyncio
async def test_resolver_runs_only_selected_sources() -> None:
    settings = Settings(enabled_sources=["crossref", "openalex", "orcid", "semantic_scholar", "core"])
    service = ResolverService(settings)
    crossref = _RecorderConnector("crossref", SourceCategory.comparison)
    openalex = _RecorderConnector("openalex", SourceCategory.comparison)
    orcid = _RecorderConnector("orcid", SourceCategory.enrichment)
    semantic_scholar = _RecorderConnector("semantic_scholar", SourceCategory.citation)
    core = _RecorderConnector("core", SourceCategory.fulltext)
    service.connectors = {"crossref": crossref, "openalex": openalex, "orcid": orcid, "semantic_scholar": semantic_scholar, "core": core}

    result = await service.resolve("10.1000/test-doi", selected_sources=["openalex", "orcid", "semantic_scholar", "core"])

    assert crossref.calls == 0
    assert openalex.calls == 1
    assert orcid.calls == 1
    assert semantic_scholar.calls == 1
    assert core.calls == 1
    assert result.requested_sources == ["openalex", "orcid", "semantic_scholar", "core"]
    assert result.selected_comparison_sources == ["openalex"]
    assert result.selected_enrichment_sources == ["orcid"]
    assert result.selected_citation_sources == ["semantic_scholar"]
    assert result.selected_fulltext_sources == ["core"]
    assert result.full_text.summary.candidate_count == 1
    assert len(result.citations) == 1
    compared_field = next((field for field in result.comparison.fields if field.field == "title"), None)
    assert compared_field is not None
    assert set(compared_field.values_by_source.keys()) == {"openalex"}
