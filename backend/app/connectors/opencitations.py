from __future__ import annotations

from urllib.parse import quote

from app.connectors.base import BaseConnector
from app.connectors.common import provenance
from app.core.config import Settings
from app.models.domain import CitationMetrics, CitationRecord, ReferenceRecord, SourceResult
from app.sources.types import SourceCategory


class OpenCitationsConnector(BaseConnector):
    source_name = "opencitations"
    source_category = SourceCategory.citation

    async def fetch(self, doi: str, client, settings: Settings, context: dict | None = None) -> SourceResult:
        encoded_doi = quote(doi, safe="")
        references_url = f"{settings.opencitations_base_url}/references/{encoded_doi}"
        citations_url = f"{settings.opencitations_base_url}/citations/{encoded_doi}"
        references_payload, reference_warning = await _get_citation_payload(client, references_url, "references")
        citations_payload, citation_warning = await _get_citation_payload(client, citations_url, "citations")
        warnings = [warning for warning in (reference_warning, citation_warning) if warning]
        return self.parse_payload(references_payload, citations_payload, warnings=warnings)

    def parse_payload(self, references_payload: list, citations_payload: list, warnings: list[str] | None = None) -> SourceResult:
        source = self.source_name
        references = _parse_opencitations_references(references_payload, source)
        citations = _parse_opencitations_citations(citations_payload, source)
        metrics = CitationMetrics(citation_count=len(citations), reference_count=len(references))
        return SourceResult(
            source=source,
            source_category=self.source_category.value,
            status="success",
            warnings=warnings or [],
            citation_metrics=metrics,
            references=references,
            citations=citations,
            raw={"references": references_payload, "citations": citations_payload},
        )


async def _get_citation_payload(client, url: str, record_type: str) -> tuple[list, str | None]:
    response = await client.get(url, follow_redirects=True)
    if response.status_code == 404:
        return [], f"OpenCitations: no {record_type} records for this DOI"
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, list):
        return [], None
    return payload, None


def _parse_opencitations_references(payload: list, source: str) -> list[ReferenceRecord]:
    if not isinstance(payload, list):
        return []
    records: list[ReferenceRecord] = []
    for item in payload:
        if not isinstance(item, dict):
            continue
        cited = _optional_str(item.get("cited"))
        if not cited:
            continue
        doi = _normalize_doi(cited)
        records.append(
            ReferenceRecord(
                title=None,
                doi=doi,
                source=source,
                url=f"https://doi.org/{doi}" if doi else None,
                provenance=[provenance(source, "references", cited, note="opencitations")],
            )
        )
    return records


def _parse_opencitations_citations(payload: list, source: str) -> list[CitationRecord]:
    if not isinstance(payload, list):
        return []
    records: list[CitationRecord] = []
    for item in payload:
        if not isinstance(item, dict):
            continue
        citing = _optional_str(item.get("citing"))
        if not citing:
            continue
        doi = _normalize_doi(citing)
        records.append(
            CitationRecord(
                title=None,
                doi=doi,
                source=source,
                url=f"https://doi.org/{doi}" if doi else None,
                provenance=[provenance(source, "citations", citing, note="opencitations")],
            )
        )
    return records


def _optional_str(value: object) -> str | None:
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def _normalize_doi(oci_value: str) -> str | None:
    lower = oci_value.lower()
    if lower.startswith("10."):
        return lower
    if "doi.org/" in lower:
        return lower.split("doi.org/")[-1]
    if lower.startswith("omid:br/"):
        return None
    return lower
