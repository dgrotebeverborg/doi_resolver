from __future__ import annotations

import asyncio

import httpx

from app.connectors.registry import get_connectors
from app.core.config import Settings
from app.models.domain import ResolveResponse, SourceResult
from app.services.citation import aggregate_citation_data
from app.services.fulltext import aggregate_full_text_data
from app.services.merge import merge_source_results
from app.sources.registry import get_default_source_ids, get_source_definition_map, get_sources_by_category
from app.sources.types import SourceCategory
from app.utils.doi import normalize_doi


class ResolverService:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.connectors = get_connectors()
        self.source_definitions = get_source_definition_map(settings)

    async def resolve(self, doi: str, selected_sources: list[str] | None = None) -> ResolveResponse:
        normalized_doi = normalize_doi(doi)
        requested_sources = self._resolve_requested_sources(selected_sources)
        selected_comparison_sources = get_sources_by_category(SourceCategory.comparison, requested_sources)
        selected_enrichment_sources = get_sources_by_category(SourceCategory.enrichment, requested_sources)
        selected_citation_sources = get_sources_by_category(SourceCategory.citation, requested_sources)
        selected_fulltext_sources = [
            source_id for source_id in requested_sources if self.source_definitions.get(source_id, None) and self.source_definitions[source_id].visible_in_fulltext
        ]
        selected_fulltext_connectors = get_sources_by_category(SourceCategory.fulltext, requested_sources)

        comparison_results = await self._run_connectors(normalized_doi, selected_comparison_sources, context=None)
        publication, authors, organizations, identifiers, comparison = merge_source_results(
            comparison_results,
            self.settings,
            comparison_sources=set(selected_comparison_sources),
        )

        enrichment_context = {"publication": publication, "authors": authors, "organizations": organizations, "identifiers": identifiers}
        enrichment_results = await self._run_connectors(normalized_doi, selected_enrichment_sources, context=enrichment_context)
        citation_context = {"publication": publication, "authors": authors, "organizations": organizations, "identifiers": identifiers}
        citation_results = await self._run_connectors(normalized_doi, selected_citation_sources, context=citation_context)
        fulltext_results = await self._run_connectors(normalized_doi, selected_fulltext_connectors, context=citation_context)

        source_results = [*comparison_results, *enrichment_results, *citation_results, *fulltext_results]
        publication, authors, organizations, identifiers, comparison = merge_source_results(
            [*comparison_results, *enrichment_results],
            self.settings,
            comparison_sources=set(selected_comparison_sources),
        )
        full_text = aggregate_full_text_data(source_results, selected_fulltext_sources)
        citation_summary, citation_metrics, references, citations, citation_sources = aggregate_citation_data(source_results)

        warnings = [warning for result in source_results for warning in result.warnings]
        errors = [_format_source_error(result.source, result.error) for result in source_results if result.error]
        successful_sources = [result.source for result in source_results if result.status == "success"]
        failed_sources = [result.source for result in source_results if result.status == "error"]

        return ResolveResponse(
            normalized_doi=normalized_doi,
            requested_sources=requested_sources,
            selected_comparison_sources=selected_comparison_sources,
            selected_enrichment_sources=selected_enrichment_sources,
            selected_citation_sources=selected_citation_sources,
            selected_fulltext_sources=selected_fulltext_sources,
            successful_sources=successful_sources,
            failed_sources=failed_sources,
            source_results=source_results,
            publication=publication,
            authors=authors,
            organizations=organizations,
            identifiers=identifiers,
            comparison=comparison,
            full_text=full_text,
            citation_summary=citation_summary,
            citation_metrics=citation_metrics,
            references=references,
            citations=citations,
            citation_sources=citation_sources,
            warnings=warnings,
            errors=errors,
        )

    async def _run_connectors(self, doi: str, enabled_sources: list[str], context: dict | None) -> list[SourceResult]:
        timeout = httpx.Timeout(self.settings.request_timeout_seconds)
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            tasks = [
                self._call_connector(self.connectors[source_name], doi, client, context=context)
                for source_name in enabled_sources
                if source_name in self.connectors
            ]
            if not tasks:
                return []
            return await asyncio.gather(*tasks)

    async def _call_connector(self, connector, doi: str, client: httpx.AsyncClient, context: dict | None = None) -> SourceResult:
        max_attempts = max(1, self.settings.retry_attempts + 1)
        last_exception: Exception | None = None

        for attempt in range(1, max_attempts + 1):
            try:
                result = await connector.fetch(doi, client, self.settings, context=context)
                if result.source_category is None:
                    result.source_category = self._connector_category_value(connector)
                return result
            except httpx.HTTPStatusError as exc:
                if _is_retryable_http_status(exc.response.status_code) and attempt < max_attempts:
                    await asyncio.sleep(self.settings.retry_backoff_seconds * attempt)
                    last_exception = exc
                    continue
                return _http_status_error_result(connector.source_name, self._connector_category_value(connector), exc)
            except httpx.TimeoutException as exc:
                if attempt < max_attempts:
                    await asyncio.sleep(self.settings.retry_backoff_seconds * attempt)
                    last_exception = exc
                    continue
                return SourceResult(
                    source=connector.source_name,
                    source_category=self._connector_category_value(connector),
                    status="error",
                    error=f"Request timed out after {attempt} attempts.",
                    error_type="timeout",
                    warnings=["Source timed out. Returning partial results."],
                )
            except httpx.RequestError as exc:
                if attempt < max_attempts:
                    await asyncio.sleep(self.settings.retry_backoff_seconds * attempt)
                    last_exception = exc
                    continue
                return SourceResult(
                    source=connector.source_name,
                    source_category=self._connector_category_value(connector),
                    status="error",
                    error=f"Network request failed: {exc.__class__.__name__}",
                    error_type="network_error",
                    warnings=["Source request failed before receiving a response."],
                )
            except Exception as exc:  # noqa: BLE001
                return SourceResult(
                    source=connector.source_name,
                    source_category=self._connector_category_value(connector),
                    status="error",
                    error=f"Unexpected error: {exc.__class__.__name__}",
                    error_type="parse_error",
                    warnings=["Source parsing failed."],
                )

        return SourceResult(
            source=connector.source_name,
            source_category=self._connector_category_value(connector),
            status="error",
            error=f"Retry attempts exhausted: {last_exception.__class__.__name__ if last_exception else 'unknown'}",
            error_type="retry_exhausted",
            warnings=["Source request retries were exhausted."],
        )

    def _resolve_requested_sources(self, selected_sources: list[str] | None) -> list[str]:
        allowed = set(self.connectors.keys())
        if selected_sources:
            requested = [source for source in selected_sources if source in allowed]
        else:
            configured = [source for source in self.settings.enabled_sources if source in allowed]
            requested = configured or [source for source in get_default_source_ids(self.settings) if source in allowed]
        return sorted(set(requested), key=requested.index)

    def _connector_category_value(self, connector) -> str:
        category = getattr(connector, "source_category", None)
        if isinstance(category, SourceCategory):
            return category.value
        source_name = getattr(connector, "source_name", "")
        definition = self.source_definitions.get(source_name)
        if definition:
            return definition.category.value
        return SourceCategory.comparison.value


def _is_retryable_http_status(status_code: int) -> bool:
    return status_code in {408, 425, 429, 500, 502, 503, 504}


def _http_status_error_result(source_name: str, source_category: str, exc: httpx.HTTPStatusError) -> SourceResult:
    status_code = exc.response.status_code
    error_type = _map_http_status_error_type(status_code)
    warning = "Source request returned an error status."
    error_message = f"HTTP {status_code}"
    if error_type == "rate_limited":
        warning = "Source rate limit reached. Try again later."
        if source_name == "semantic_scholar":
            warning = "Semantic Scholar rate limit reached. Add SEMANTIC_SCHOLAR_API_KEY in .env for higher limits."
    elif error_type == "not_found":
        warning = f"{source_name} has no record for this DOI (it may not index this item)."
        error_message = f"{source_name}: no record found for this DOI"

    return SourceResult(
        source=source_name,
        source_category=source_category,
        status="error",
        error=error_message,
        error_type=error_type,
        warnings=[warning],
    )


def _map_http_status_error_type(status_code: int) -> str:
    if status_code == 404:
        return "not_found"
    if status_code == 429:
        return "rate_limited"
    if status_code in {400, 422}:
        return "bad_request"
    if 500 <= status_code <= 599:
        return "upstream_http_error"
    return "http_error"


def _format_source_error(source: str, error: str | None) -> str:
    if not error:
        return source
    normalized_error = error.strip()
    if normalized_error.lower().startswith(f"{source.lower()}:"):
        return normalized_error
    return f"{source}: {normalized_error}"
