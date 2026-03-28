from __future__ import annotations

from app.connectors.base import BaseConnector
from app.connectors.common import make_identifier, provenance
from app.core.config import Settings
from app.models.domain import FullTextCandidate, Organization, Person, Publication, RelatedIdentifier, SourceResult
from app.sources.types import SourceCategory


class EuropePmcConnector(BaseConnector):
    source_name = "europepmc"
    source_category = SourceCategory.comparison

    async def fetch(self, doi: str, client, settings: Settings, context: dict | None = None) -> SourceResult:
        url = f"{settings.europepmc_base_url}/search"
        params = {"query": f'DOI:"{doi}"', "format": "json", "pageSize": 1}
        response = await client.get(url, params=params)
        response.raise_for_status()
        payload = response.json()
        return self.parse_payload(payload)

    def parse_payload(self, payload: dict) -> SourceResult:
        source = self.source_name
        results = payload.get("resultList", {}).get("result", []) or []
        if not results:
            return SourceResult(
                source=source,
                source_category=self.source_category.value,
                status="error",
                error="Europe PMC: no record found for this DOI",
                error_type="not_found",
                warnings=["Europe PMC has no record for this DOI (it may not index this item)."],
                raw=payload,
            )

        item = results[0] if isinstance(results[0], dict) else {}
        full_text_url = _extract_full_text_url(item.get("fullTextUrlList"))
        title = _optional_str(item.get("title"))
        abstract = _optional_str(item.get("abstractText"))
        journal = _optional_str(item.get("journalTitle"))
        publication = Publication(
            title=title,
            journal=journal,
            published_year=_to_int(item.get("pubYear")),
            published_date=_optional_str(item.get("firstPublicationDate")),
            publication_type=_optional_str(item.get("pubType")),
            abstract=abstract,
            open_access_status="open" if _to_bool(item.get("isOpenAccess")) else "closed",
            record_status="active",
            related_identifiers=_related_identifiers(item, source),
            url=full_text_url,
            provenance=[
                provenance(source, "title", title),
                provenance(source, "journal", journal),
                provenance(source, "pubYear", _optional_str(item.get("pubYear"))),
            ],
        )

        authors = _parse_authors(item, source)
        identifiers = _parse_identifiers(item, source)
        full_text_candidates = _parse_fulltext_candidates(item, source)
        return SourceResult(
            source=source,
            source_category=self.source_category.value,
            status="success",
            publication=publication,
            authors=authors,
            organizations=[],
            identifiers=identifiers,
            full_text_candidates=full_text_candidates,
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


def _to_bool(value: object) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.lower() in {"y", "yes", "true", "1"}
    return False


def _parse_identifiers(item: dict, source: str) -> list:
    identifiers = []
    doi = _optional_str(item.get("doi"))
    if doi:
        identifiers.append(make_identifier(source, "doi", doi.lower(), "doi", f"https://doi.org/{doi}"))
    pmid = _optional_str(item.get("pmid"))
    if pmid:
        identifiers.append(make_identifier(source, "pmid", pmid, "pmid"))
    pmcid = _optional_str(item.get("pmcid"))
    if pmcid:
        identifiers.append(make_identifier(source, "pmcid", pmcid, "pmcid"))
    return identifiers


def _parse_authors(item: dict, source: str) -> list[Person]:
    authors: list[Person] = []
    author_list = item.get("authorList", {}).get("author", [])
    if not isinstance(author_list, list):
        return authors
    for raw_author in author_list:
        if not isinstance(raw_author, dict):
            continue
        name = _optional_str(raw_author.get("fullName")) or _optional_str(raw_author.get("authorString"))
        if not name:
            continue
        authors.append(
            Person(
                full_name=name,
                provenance=[provenance(source, "authorList.author", name)],
            )
        )
    return authors


def _related_identifiers(item: dict, source: str) -> list[RelatedIdentifier]:
    related = []
    pmid = _optional_str(item.get("pmid"))
    if pmid:
        related.append(
            RelatedIdentifier(
                relation_type="same_as",
                identifier_type="pmid",
                value=pmid,
                provenance=[provenance(source, "pmid", pmid, note="same_as")],
            )
        )
    pmcid = _optional_str(item.get("pmcid"))
    if pmcid:
        related.append(
            RelatedIdentifier(
                relation_type="same_as",
                identifier_type="pmcid",
                value=pmcid,
                provenance=[provenance(source, "pmcid", pmcid, note="same_as")],
            )
        )
    return related


def _extract_full_text_url(full_text_obj: object) -> str | None:
    if not isinstance(full_text_obj, dict):
        return None
    items = full_text_obj.get("fullTextUrl")
    if not isinstance(items, list) or not items:
        return None
    first = items[0]
    if not isinstance(first, dict):
        return None
    return _optional_str(first.get("url"))


def _parse_fulltext_candidates(item: dict, source: str) -> list[FullTextCandidate]:
    full_text_obj = item.get("fullTextUrlList")
    if not isinstance(full_text_obj, dict):
        return []
    items = full_text_obj.get("fullTextUrl")
    if not isinstance(items, list):
        return []

    candidates: list[FullTextCandidate] = []
    for index, raw_item in enumerate(items):
        if not isinstance(raw_item, dict):
            continue
        url = _optional_str(raw_item.get("url"))
        if not url:
            continue
        document_style = (_optional_str(raw_item.get("documentStyle")) or "").lower()
        site = _optional_str(raw_item.get("site"))
        link_type, format_value = _europepmc_link_type(document_style)
        access_status = "open" if _to_bool(item.get("isOpenAccess")) else "unknown"
        notes = ["Europe PMC full text location."]
        if site:
            notes.append(f"Site: {site}")
        candidates.append(
            FullTextCandidate(
                id=f"{source}:fulltext:{index}",
                source=source,
                source_category=SourceCategory.comparison.value,
                url=url,
                label="Europe PMC full text",
                link_type=link_type,
                format=format_value,
                access_status=access_status,
                is_primary_from_source=index == 0,
                host_type="repository",
                notes=notes,
                provenance=[provenance(source, "fullTextUrlList.fullTextUrl", url, note=document_style or None)],
                raw_fields={"document_style": document_style or None, "site": site},
            )
        )
    return candidates


def _europepmc_link_type(document_style: str) -> tuple[str, str | None]:
    if "pdf" in document_style:
        return "pdf", "pdf"
    if "html" in document_style:
        return "html", "html"
    if "xml" in document_style:
        return "xml", "xml"
    return "repository_landing", None
