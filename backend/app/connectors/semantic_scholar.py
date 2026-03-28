from __future__ import annotations

from urllib.parse import quote

from app.connectors.base import BaseConnector
from app.connectors.common import provenance
from app.core.config import Settings
from app.models.domain import CitationMetrics, CitationRecord, ReferenceRecord, SourceResult
from app.sources.types import SourceCategory


class SemanticScholarConnector(BaseConnector):
    source_name = "semantic_scholar"
    source_category = SourceCategory.citation

    async def fetch(self, doi: str, client, settings: Settings, context: dict | None = None) -> SourceResult:
        fields = ",".join(
            [
                "title",
                "abstract",
                "citationCount",
                "referenceCount",
                "venue",
                "year",
                "externalIds",
                "references.title",
                "references.externalIds",
                "references.paperId",
                "citations.title",
                "citations.externalIds",
                "citations.paperId",
            ]
        )
        encoded = quote(f"DOI:{doi}", safe="")
        url = f"{settings.semantic_scholar_base_url}/paper/{encoded}"
        headers = {}
        if settings.semantic_scholar_api_key:
            headers["x-api-key"] = settings.semantic_scholar_api_key
        response = await client.get(url, params={"fields": fields}, headers=headers or None)
        response.raise_for_status()
        payload = response.json()
        return self.parse_payload(payload)

    def parse_payload(self, payload: dict) -> SourceResult:
        source = self.source_name
        references = []
        for item in payload.get("references", []) or []:
            if not isinstance(item, dict):
                continue
            doi = _extract_external_doi(item.get("externalIds"))
            title = _optional_str(item.get("title"))
            if not doi and not title:
                continue
            references.append(
                ReferenceRecord(
                    title=title,
                    doi=doi,
                    source=source,
                    url=f"https://doi.org/{doi}" if doi else None,
                    provenance=[provenance(source, "references", doi or title, note="semantic_scholar")],
                )
            )

        citations = []
        for item in payload.get("citations", []) or []:
            if not isinstance(item, dict):
                continue
            doi = _extract_external_doi(item.get("externalIds"))
            title = _optional_str(item.get("title"))
            if not doi and not title:
                continue
            citations.append(
                CitationRecord(
                    title=title,
                    doi=doi,
                    source=source,
                    url=f"https://doi.org/{doi}" if doi else None,
                    provenance=[provenance(source, "citations", doi or title, note="semantic_scholar")],
                )
            )

        metrics = CitationMetrics(
            citation_count=_to_int(payload.get("citationCount")),
            reference_count=_to_int(payload.get("referenceCount")),
        )

        return SourceResult(
            source=source,
            source_category=self.source_category.value,
            status="success",
            citation_metrics=metrics,
            references=references,
            citations=citations,
            raw=payload,
        )


def _optional_str(value: object) -> str | None:
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def _to_int(value: object) -> int | None:
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.isdigit():
        return int(value)
    return None


def _extract_external_doi(external_ids: object) -> str | None:
    if not isinstance(external_ids, dict):
        return None
    value = external_ids.get("DOI")
    if isinstance(value, str) and value.strip():
        return value.strip().lower()
    return None
