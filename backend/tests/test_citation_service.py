from app.models.domain import CitationMetrics, CitationRecord, ReferenceRecord, SourceResult
from app.services.citation import aggregate_citation_data


def test_aggregate_citation_data_collects_and_summarizes() -> None:
    source_results = [
        SourceResult(
            source="semantic_scholar",
            source_category="citation",
            status="success",
            citation_metrics=CitationMetrics(citation_count=10, reference_count=7),
            references=[ReferenceRecord(source="semantic_scholar", doi="10.1000/r1")],
            citations=[CitationRecord(source="semantic_scholar", doi="10.2000/c1")],
        ),
        SourceResult(
            source="opencitations",
            source_category="citation",
            status="success",
            citation_metrics=CitationMetrics(citation_count=12, reference_count=8),
            references=[ReferenceRecord(source="opencitations", doi="10.1000/r2")],
            citations=[CitationRecord(source="opencitations", doi="10.2000/c2")],
        ),
        SourceResult(source="crossref", source_category="comparison", status="success"),
    ]

    summary, metrics, references, citations, sources = aggregate_citation_data(source_results)

    assert summary.total_references == 2
    assert summary.total_citations == 2
    assert set(summary.citation_sources_with_data) == {"semantic_scholar", "opencitations"}
    assert metrics.reference_count == 8
    assert metrics.citation_count == 12
    assert len(references) == 2
    assert len(citations) == 2
    assert len(sources) == 2
