from __future__ import annotations

from app.connectors.base import BaseConnector
from app.connectors.common import make_identifier, provenance
from app.core.config import Settings
from app.models.domain import FullTextCandidate, Organization, Person, Publication, RelatedIdentifier, SourceResult
from app.sources.types import SourceCategory


class CrossrefConnector(BaseConnector):
    source_name = "crossref"
    source_category = SourceCategory.comparison

    async def fetch(self, doi: str, client, settings: Settings, context: dict | None = None) -> SourceResult:
        url = f"{settings.crossref_base_url}/works/{doi}"
        headers = _build_headers(settings)
        response = await client.get(url, headers=headers)
        response.raise_for_status()
        payload = response.json()
        return self.parse_payload(payload)

    def parse_payload(self, payload: dict) -> SourceResult:
        message = payload.get("message", {})
        source = self.source_name
        title = _first(message.get("title"))
        journal = _first(message.get("container-title"))
        published_date_parts = (
            message.get("published-print", {}).get("date-parts")
            or message.get("published-online", {}).get("date-parts")
            or []
        )
        year = _extract_year(published_date_parts)
        published_date = _extract_date(published_date_parts)
        abstract = _clean_abstract(message.get("abstract"))
        subjects = [str(item).strip() for item in message.get("subject", []) if str(item).strip()]
        license_url = _first_license_url(message.get("license"))
        pages = message.get("page")
        related_identifiers = _parse_related_identifiers(message.get("relation"), source)
        is_retracted, status, status_notes = _crossref_status(message, related_identifiers)
        publication = Publication(
            title=title,
            journal=journal,
            publisher=message.get("publisher"),
            published_year=year,
            published_date=published_date,
            publication_type=message.get("type"),
            volume=message.get("volume"),
            issue=message.get("issue"),
            pages=pages,
            language=message.get("language"),
            abstract=abstract,
            reference_count=message.get("reference-count"),
            cited_by_count=message.get("is-referenced-by-count"),
            subjects=subjects,
            license=license_url,
            record_status=status,
            is_retracted=is_retracted,
            status_notes=status_notes,
            related_identifiers=related_identifiers,
            url=message.get("URL"),
            provenance=[
                provenance(source, "title", title),
                provenance(source, "journal", journal),
                provenance(source, "published_year", str(year) if year else None),
            ],
        )

        authors: list[Person] = []
        organizations: list[Organization] = []
        for item in message.get("author", []):
            given = item.get("given")
            family = item.get("family")
            full_name = " ".join(part for part in [given, family] if part).strip() or item.get("name") or "Unknown"
            identifiers = []
            if item.get("ORCID"):
                orcid = item["ORCID"].split("/")[-1]
                identifiers.append(make_identifier(source, "orcid", orcid, "author.orcid", item["ORCID"]))

            affiliations = [aff.get("name") for aff in item.get("affiliation", []) if aff.get("name")]
            for aff_name in affiliations:
                organizations.append(
                    Organization(
                        name=aff_name,
                        provenance=[provenance(source, "author.affiliation", aff_name, note=f"author={full_name}")],
                    )
                )

            authors.append(
                Person(
                    full_name=full_name,
                    given_name=given,
                    family_name=family,
                    identifiers=identifiers,
                    affiliations=affiliations,
                    provenance=[provenance(source, "author", full_name)],
                )
            )

        identifiers = [
            make_identifier(source, "doi", message.get("DOI", ""), "DOI", message.get("URL")),
        ]
        if message.get("ISSN"):
            for issn in message["ISSN"]:
                identifiers.append(make_identifier(source, "issn", issn, "ISSN"))

        full_text_candidates = _parse_crossref_full_text_links(message.get("link"), source)

        return SourceResult(
            source=source,
            source_category=self.source_category.value,
            status="success",
            publication=publication,
            authors=authors,
            organizations=organizations,
            identifiers=[identifier for identifier in identifiers if identifier.value],
            full_text_candidates=full_text_candidates,
            raw=payload,
        )


def _first(values: list[str] | None) -> str | None:
    if not values:
        return None
    return values[0]


def _extract_year(date_parts: list[list[int]] | list) -> int | None:
    if not date_parts:
        return None
    first = date_parts[0]
    if not first:
        return None
    return int(first[0])


def _build_headers(settings: Settings) -> dict[str, str]:
    if settings.user_agent_email:
        return {"User-Agent": f"doi-resolver/0.1 (mailto:{settings.user_agent_email})"}
    return {}


def _extract_date(date_parts: list[list[int]] | list) -> str | None:
    if not date_parts:
        return None
    first = date_parts[0]
    if not first:
        return None
    year = str(first[0]).zfill(4)
    month = str(first[1]).zfill(2) if len(first) > 1 else "01"
    day = str(first[2]).zfill(2) if len(first) > 2 else "01"
    return f"{year}-{month}-{day}"


def _clean_abstract(raw_abstract: str | None) -> str | None:
    if not raw_abstract:
        return None
    text = raw_abstract.replace("<jats:p>", "").replace("</jats:p>", "")
    return " ".join(text.split()).strip() or None


def _first_license_url(licenses: list[dict] | None) -> str | None:
    if not licenses:
        return None
    first = licenses[0] or {}
    return first.get("URL")


def _parse_related_identifiers(relation: dict | None, source: str) -> list[RelatedIdentifier]:
    if not isinstance(relation, dict):
        return []
    related = []
    for relation_type, items in relation.items():
        if not isinstance(items, list):
            continue
        for item in items:
            if not isinstance(item, dict):
                continue
            identifier = item.get("id")
            if not isinstance(identifier, str) or not identifier.strip():
                continue
            identifier_type = "doi" if identifier.lower().startswith("10.") else "other"
            url = f"https://doi.org/{identifier}" if identifier_type == "doi" else None
            related.append(
                RelatedIdentifier(
                    relation_type=relation_type,
                    identifier_type=identifier_type,
                    value=identifier,
                    url=url,
                    provenance=[provenance(source, "relation", identifier, note=relation_type)],
                )
            )
    return related


def _crossref_status(message: dict, related: list[RelatedIdentifier]) -> tuple[bool | None, str | None, list[str]]:
    notes = []
    work_type = (message.get("type") or "").lower()
    status = None
    is_retracted = None
    if work_type:
        status = work_type
        notes.append(f"Crossref type: {work_type}")
    if work_type in {"retraction", "withdrawal"}:
        is_retracted = True
    for related_identifier in related:
        relation = related_identifier.relation_type.lower()
        if "retract" in relation or relation in {"is-update-to", "updates"}:
            is_retracted = True
            notes.append(f"Crossref relation indicates status change: {relation}")
            break
    return is_retracted, status, notes


def _parse_crossref_full_text_links(raw_links: object, source: str) -> list[FullTextCandidate]:
    if not isinstance(raw_links, list):
        return []
    candidates: list[FullTextCandidate] = []
    for index, item in enumerate(raw_links):
        if not isinstance(item, dict):
            continue
        url = item.get("URL")
        if not isinstance(url, str) or not url.strip():
            continue
        content_type = str(item.get("content-type") or "").lower()
        intended = str(item.get("intended-application") or "").lower()
        content_version = str(item.get("content-version") or "").strip() or None
        link_type = "text_mining" if "text-mining" in intended else _link_type_from_content_type(content_type)
        format_value = _format_from_content_type(content_type)
        notes = []
        if link_type == "text_mining":
            notes.append("Crossref text-mining link; access may be restricted.")
        access_status = "unknown" if link_type == "text_mining" else "likely_open"
        candidates.append(
            FullTextCandidate(
                id=f"{source}:link:{index}",
                source=source,
                source_category=SourceCategory.comparison.value,
                url=url.strip(),
                label="Crossref full text link",
                link_type=link_type,
                format=format_value,
                access_status=access_status,
                is_primary_from_source=index == 0,
                version=content_version,
                notes=notes,
                provenance=[provenance(source, "link", url.strip(), note=intended or None)],
                raw_fields={
                    "content_type": content_type or None,
                    "intended_application": intended or None,
                    "content_version": content_version,
                },
            )
        )
    return candidates


def _format_from_content_type(content_type: str) -> str | None:
    if "pdf" in content_type:
        return "pdf"
    if "xml" in content_type:
        return "xml"
    if "html" in content_type:
        return "html"
    return None


def _link_type_from_content_type(content_type: str) -> str:
    if "pdf" in content_type:
        return "pdf"
    if "xml" in content_type:
        return "xml"
    if "html" in content_type:
        return "html"
    return "unknown"
