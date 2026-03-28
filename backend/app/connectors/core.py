from __future__ import annotations

from urllib.parse import quote

from app.connectors.base import BaseConnector
from app.connectors.common import provenance
from app.core.config import Settings
from app.models.domain import FullTextCandidate, SourceResult
from app.sources.types import SourceCategory


class CoreConnector(BaseConnector):
    source_name = "core"
    source_category = SourceCategory.fulltext

    async def fetch(self, doi: str, client, settings: Settings, context: dict | None = None) -> SourceResult:
        if not settings.core_api_key:
            return SourceResult(
                source=self.source_name,
                source_category=self.source_category.value,
                status="skipped",
                warnings=["CORE skipped: set CORE_API_KEY in .env to enable this source."],
            )

        headers = {"Authorization": f"Bearer {settings.core_api_key}"}
        encoded_doi = quote(doi, safe="")
        direct_url = f"{settings.core_base_url}/articles/get/{encoded_doi}"
        response = await client.get(direct_url, headers=headers, follow_redirects=True)

        if response.status_code == 404:
            search_url = f"{settings.core_base_url}/search/works"
            response = await client.get(search_url, params={"q": f"doi:{doi}", "limit": 1}, headers=headers, follow_redirects=True)
        response.raise_for_status()
        payload = response.json()
        return self.parse_payload(payload)

    def parse_payload(self, payload: dict) -> SourceResult:
        source = self.source_name
        item = _extract_core_item(payload)
        if not item:
            return SourceResult(
                source=source,
                source_category=self.source_category.value,
                status="success",
                warnings=["CORE returned no records for this DOI."],
                raw=payload,
            )

        candidates = _parse_core_candidates(item, source)
        if not candidates:
            return SourceResult(
                source=source,
                source_category=self.source_category.value,
                status="success",
                warnings=["CORE returned a record but no candidate full text links."],
                raw=payload,
            )

        return SourceResult(
            source=source,
            source_category=self.source_category.value,
            status="success",
            full_text_candidates=candidates,
            raw=payload,
        )


def _extract_core_item(payload: object) -> dict | None:
    if isinstance(payload, dict):
        if isinstance(payload.get("results"), list) and payload["results"]:
            first = payload["results"][0]
            if isinstance(first, dict):
                return first
        return payload
    return None


def _parse_core_candidates(item: dict, source: str) -> list[FullTextCandidate]:
    doi = str(item.get("doi") or "").strip()
    version = _optional_str(item.get("documentType"))
    license_value = _optional_str(item.get("license"))
    candidates: list[FullTextCandidate] = []

    links = [
        ("downloadUrl", "PDF", "pdf", "pdf", "likely_open"),
        ("fullTextLink", "Full text", "html", "html", "likely_open"),
        ("sourceFulltextUrls", "Repository landing page", "repository_landing", None, "likely_open"),
    ]
    for key, label, link_type, fmt, access in links:
        raw = item.get(key)
        for index, url in enumerate(_as_url_list(raw)):
            candidates.append(
                FullTextCandidate(
                    id=f"{source}:{key}:{index}",
                    source=source,
                    source_category=SourceCategory.fulltext.value,
                    url=url,
                    label=label,
                    link_type=link_type,
                    format=fmt,
                    access_status=access,
                    is_primary_from_source=index == 0,
                    host_type="repository",
                    version=version,
                    license=license_value,
                    notes=["CORE repository-discovery candidate."],
                    provenance=[provenance(source, key, url, note=f"doi={doi}" if doi else None)],
                    raw_fields={"field": key},
                )
            )
    return candidates


def _as_url_list(value: object) -> list[str]:
    if isinstance(value, str) and value.strip():
        return [value.strip()]
    if isinstance(value, list):
        return [item.strip() for item in value if isinstance(item, str) and item.strip()]
    return []


def _optional_str(value: object) -> str | None:
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None
