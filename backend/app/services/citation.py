from __future__ import annotations

from app.models.domain import CitationMetrics, CitationRecord, CitationSourceResult, CitationSummary, ReferenceRecord, SourceResult


def aggregate_citation_data(source_results: list[SourceResult]) -> tuple[
    CitationSummary,
    CitationMetrics,
    list[ReferenceRecord],
    list[CitationRecord],
    list[CitationSourceResult],
]:
    citation_results = [result for result in source_results if result.source_category == "citation"]
    reference_map: dict[tuple[str, str | None], ReferenceRecord] = {}
    citation_map: dict[tuple[str, str | None], CitationRecord] = {}
    source_details: list[CitationSourceResult] = []

    for result in citation_results:
        for reference in result.references:
            key = (reference.source, (reference.doi or reference.url or reference.title or "").lower())
            if key not in reference_map:
                reference_map[key] = reference
        for citation in result.citations:
            key = (citation.source, (citation.doi or citation.url or citation.title or "").lower())
            if key not in citation_map:
                citation_map[key] = citation

        source_details.append(
            CitationSourceResult(
                source=result.source,
                status=result.status,
                citation_metrics=result.citation_metrics,
                reference_count=len(result.references),
                citation_count=len(result.citations),
                warnings=result.warnings,
                error=result.error,
            )
        )

    references = list(reference_map.values())
    citations = list(citation_map.values())
    summary = CitationSummary(
        total_references=len(references),
        total_citations=len(citations),
        citation_sources_with_data=[
            source.source
            for source in source_details
            if source.status == "success"
            and (source.reference_count > 0 or source.citation_count > 0 or _has_positive_metric(source.citation_metrics))
        ],
    )

    metrics = CitationMetrics(
        citation_count=max((detail.citation_metrics.citation_count for detail in source_details if detail.citation_metrics and detail.citation_metrics.citation_count is not None), default=None),
        reference_count=max((detail.citation_metrics.reference_count for detail in source_details if detail.citation_metrics and detail.citation_metrics.reference_count is not None), default=None),
    )

    return summary, metrics, references, citations, source_details


def _has_positive_metric(metrics: CitationMetrics | None) -> bool:
    if metrics is None:
        return False
    return bool((metrics.reference_count is not None and metrics.reference_count > 0) or (metrics.citation_count is not None and metrics.citation_count > 0))
