from __future__ import annotations

from urllib.parse import urlparse

from app.models.domain import FullTextCandidate, FullTextResponseSection, FullTextSourceResult, FullTextSummary, SourceResult


def aggregate_full_text_data(
    source_results: list[SourceResult],
    selected_fulltext_sources: list[str],
) -> FullTextResponseSection:
    by_source = {result.source: result for result in source_results}
    source_sections: list[FullTextSourceResult] = []
    all_candidates: list[FullTextCandidate] = []
    warnings: list[str] = []

    for source in selected_fulltext_sources:
        result = by_source.get(source)
        if not result:
            source_sections.append(
                FullTextSourceResult(
                    source=source,
                    success=False,
                    warnings=["Source was selected for full text discovery but did not execute."],
                )
            )
            continue

        candidates = [_with_candidate_defaults(item) for item in result.full_text_candidates]
        if result.status == "success" and not candidates:
            source_warning = "Source returned no candidate full text locations for this DOI."
            warnings.append(f"{source}: {source_warning}")
            source_warnings = [*result.warnings, source_warning]
        else:
            source_warnings = list(result.warnings)

        source_sections.append(
            FullTextSourceResult(
                source=source,
                success=result.status == "success",
                candidates=candidates,
                warnings=source_warnings,
                raw_metadata_summary={
                    "status": result.status,
                    "candidate_count": len(candidates),
                },
            )
        )
        all_candidates.extend(candidates)

    deduped = _dedupe_candidates(all_candidates)
    ranked = sorted(deduped, key=_ranking_key)
    if ranked:
        ranked[0].is_best_candidate = True
    summary = FullTextSummary(
        has_any_full_text_candidate=bool(ranked),
        best_candidate=ranked[0] if ranked else None,
        candidate_count=len(ranked),
        open_candidate_count=sum(1 for item in ranked if item.access_status == "open"),
        likely_open_candidate_count=sum(1 for item in ranked if item.access_status == "likely_open"),
        restricted_candidate_count=sum(1 for item in ranked if item.access_status == "restricted"),
        sources_with_candidates=sorted({item.source for item in ranked}),
        warnings=warnings,
    )
    return FullTextResponseSection(summary=summary, candidates=ranked, source_results=source_sections, warnings=warnings)


def _with_candidate_defaults(candidate: FullTextCandidate) -> FullTextCandidate:
    copied = candidate.model_copy(deep=True)
    copied.domain = copied.domain or _extract_domain(copied.url)
    copied.link_type = copied.link_type or "unknown"
    copied.access_status = copied.access_status or "unknown"
    return copied


def _dedupe_candidates(candidates: list[FullTextCandidate]) -> list[FullTextCandidate]:
    deduped: dict[str, FullTextCandidate] = {}
    for candidate in candidates:
        key = _canonical_url(candidate.url)
        existing = deduped.get(key)
        if not existing:
            deduped[key] = candidate.model_copy(deep=True)
            continue
        existing.notes = sorted({*existing.notes, *candidate.notes})
        existing.provenance.extend(candidate.provenance)
        if _access_rank(candidate.access_status) > _access_rank(existing.access_status):
            existing.access_status = candidate.access_status
        if _format_rank(candidate.format) > _format_rank(existing.format):
            existing.format = candidate.format
        if not existing.license and candidate.license:
            existing.license = candidate.license
        if not existing.version and candidate.version:
            existing.version = candidate.version
        if candidate.is_primary_from_source:
            existing.is_primary_from_source = True
    return list(deduped.values())


def _ranking_key(candidate: FullTextCandidate) -> tuple[int, int, int, str]:
    return (
        -_access_rank(candidate.access_status),
        -_link_type_rank(candidate.link_type),
        -_format_rank(candidate.format),
        candidate.url,
    )


def _access_rank(access_status: str | None) -> int:
    if access_status == "open":
        return 4
    if access_status == "likely_open":
        return 3
    if access_status == "unknown":
        return 2
    if access_status == "restricted":
        return 1
    return 0


def _link_type_rank(link_type: str | None) -> int:
    mapping = {
        "pdf": 7,
        "xml": 6,
        "html": 5,
        "repository_landing": 4,
        "publisher_landing": 3,
        "text_mining": 2,
        "landing_page": 1,
        "unknown": 0,
    }
    return mapping.get((link_type or "unknown").lower(), 0)


def _format_rank(fmt: str | None) -> int:
    mapping = {"pdf": 3, "xml": 2, "html": 1}
    return mapping.get((fmt or "").lower(), 0)


def _canonical_url(url: str) -> str:
    parsed = urlparse(url.strip())
    normalized_path = parsed.path.rstrip("/") or "/"
    return f"{parsed.scheme.lower()}://{parsed.netloc.lower()}{normalized_path}"


def _extract_domain(url: str) -> str | None:
    parsed = urlparse(url)
    return parsed.netloc.lower() or None
