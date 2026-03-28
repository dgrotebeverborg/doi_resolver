from __future__ import annotations

from app.connectors.base import BaseConnector
from app.connectors.common import make_identifier, provenance
from app.core.config import Settings
from app.models.domain import Organization, Person, Publication, RelatedIdentifier, SourceResult
from app.sources.types import SourceCategory


class OpenAlexConnector(BaseConnector):
    source_name = "openalex"
    source_category = SourceCategory.comparison

    async def fetch(self, doi: str, client, settings: Settings, context: dict | None = None) -> SourceResult:
        url = f"{settings.openalex_base_url}/works/https://doi.org/{doi}"
        response = await client.get(url)
        response.raise_for_status()
        payload = response.json()
        return self.parse_payload(payload)

    def parse_payload(self, payload: dict) -> SourceResult:
        source = self.source_name
        title = payload.get("title")
        primary_location = payload.get("primary_location") or {}
        host_venue = primary_location.get("source") or {}
        journal = host_venue.get("display_name")
        biblio = payload.get("biblio") or {}
        open_access = payload.get("open_access") or {}
        abstract = _abstract_from_inverted_index(payload.get("abstract_inverted_index"))
        subjects = _subjects_from_concepts(payload.get("concepts"))
        keywords = _keywords_from_payload(payload.get("keywords"))
        pages = _pages_from_biblio(biblio)
        location_url = primary_location.get("landing_page_url") or primary_location.get("pdf_url")
        if not isinstance(location_url, str):
            location_url = payload.get("id")
        is_retracted = payload.get("is_retracted") if isinstance(payload.get("is_retracted"), bool) else None
        record_status = "retracted" if is_retracted else "active"
        status_notes = ["OpenAlex flagged work as retracted."] if is_retracted else []
        related_identifiers = _parse_related_identifiers(payload, source)

        publication = Publication(
            title=title,
            journal=journal,
            publisher=host_venue.get("host_organization_name"),
            published_year=payload.get("publication_year"),
            published_date=payload.get("publication_date"),
            publication_type=payload.get("type"),
            volume=_to_optional_str(biblio.get("volume")),
            issue=_to_optional_str(biblio.get("issue")),
            pages=pages,
            language=_to_optional_str(payload.get("language")),
            abstract=abstract,
            open_access_status=_to_optional_str(open_access.get("oa_status")),
            open_access_url=_to_optional_str(open_access.get("oa_url")),
            cited_by_count=payload.get("cited_by_count"),
            reference_count=payload.get("referenced_works_count"),
            subjects=subjects,
            keywords=keywords,
            record_status=record_status,
            is_retracted=is_retracted,
            status_notes=status_notes,
            related_identifiers=related_identifiers,
            url=location_url,
            provenance=[
                provenance(source, "title", title),
                provenance(source, "journal", journal),
                provenance(source, "published_year", str(payload.get("publication_year")) if payload.get("publication_year") else None),
            ],
        )

        authors: list[Person] = []
        organizations: list[Organization] = []
        for authorship in payload.get("authorships", []):
            if not isinstance(authorship, dict):
                continue

            author_obj = authorship.get("author") or {}
            name = author_obj.get("display_name") or "Unknown"
            identifiers = []
            author_orcid = author_obj.get("orcid")
            if isinstance(author_orcid, str) and author_orcid:
                orcid = author_orcid.split("/")[-1]
                identifiers.append(make_identifier(source, "orcid", orcid, "author.orcid", author_orcid))
            author_id = author_obj.get("id")
            if isinstance(author_id, str) and author_id:
                identifiers.append(
                    make_identifier(source, "openalex_author", author_id.split("/")[-1], "author.id", author_id)
                )

            affiliations: list[str] = []
            for institution in authorship.get("institutions") or []:
                if not isinstance(institution, dict):
                    continue
                inst_name = institution.get("display_name")
                if not inst_name:
                    continue
                affiliations.append(inst_name)
                org_identifiers = []
                institution_ror = institution.get("ror")
                if isinstance(institution_ror, str) and institution_ror:
                    org_identifiers.append(
                        make_identifier(source, "ror", institution_ror.split("/")[-1], "institution.ror", institution_ror)
                    )
                institution_id = institution.get("id")
                if isinstance(institution_id, str) and institution_id:
                    org_identifiers.append(
                        make_identifier(
                            source,
                            "openalex_institution",
                            institution_id.split("/")[-1],
                            "institution.id",
                            institution_id,
                        )
                    )
                organizations.append(
                    Organization(
                        name=inst_name,
                        country=institution.get("country_code"),
                        identifiers=org_identifiers,
                        provenance=[provenance(source, "authorship.institution", inst_name, note=f"author={name}")],
                    )
                )

            authors.append(
                Person(
                    full_name=name,
                    identifiers=identifiers,
                    affiliations=affiliations,
                    provenance=[provenance(source, "authorship.author", name)],
                )
            )

        identifiers = []
        payload_doi = payload.get("doi")
        if isinstance(payload_doi, str) and payload_doi:
            identifiers.append(make_identifier(source, "doi", payload_doi.split("doi.org/")[-1], "doi", payload_doi))
        payload_id = payload.get("id")
        if isinstance(payload_id, str) and payload_id:
            identifiers.append(make_identifier(source, "openalex", payload_id.split("/")[-1], "id", payload_id))

        return SourceResult(
            source=source,
            source_category=self.source_category.value,
            status="success",
            publication=publication,
            authors=authors,
            organizations=organizations,
            identifiers=identifiers,
            raw=payload,
        )


def _abstract_from_inverted_index(index: dict | None) -> str | None:
    if not isinstance(index, dict) or not index:
        return None
    terms: list[tuple[int, str]] = []
    for token, positions in index.items():
        if not isinstance(token, str) or not isinstance(positions, list):
            continue
        for position in positions:
            if isinstance(position, int):
                terms.append((position, token))
    if not terms:
        return None
    return " ".join(term for _, term in sorted(terms, key=lambda item: item[0])).strip() or None


def _subjects_from_concepts(concepts: list | None) -> list[str]:
    if not isinstance(concepts, list):
        return []
    values: list[str] = []
    for concept in concepts:
        if not isinstance(concept, dict):
            continue
        name = concept.get("display_name")
        if isinstance(name, str) and name.strip():
            values.append(name.strip())
    return sorted(set(values))


def _keywords_from_payload(raw_keywords: list | None) -> list[str]:
    if not isinstance(raw_keywords, list):
        return []
    values: list[str] = []
    for item in raw_keywords:
        if isinstance(item, str) and item.strip():
            values.append(item.strip())
            continue
        if isinstance(item, dict):
            keyword = item.get("display_name") or item.get("keyword")
            if isinstance(keyword, str) and keyword.strip():
                values.append(keyword.strip())
    return sorted(set(values))


def _pages_from_biblio(biblio: dict) -> str | None:
    first_page = biblio.get("first_page")
    last_page = biblio.get("last_page")
    if isinstance(first_page, str) and first_page.strip():
        if isinstance(last_page, str) and last_page.strip():
            return f"{first_page.strip()}-{last_page.strip()}"
        return first_page.strip()
    return None


def _to_optional_str(value: object) -> str | None:
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def _parse_related_identifiers(payload: dict, source: str) -> list[RelatedIdentifier]:
    parsed: list[RelatedIdentifier] = []
    ids_obj = payload.get("ids") or {}
    if isinstance(ids_obj, dict):
        for key in ("pmid", "pmcid", "mag"):
            value = _to_optional_str(ids_obj.get(key))
            if not value:
                continue
            parsed.append(
                RelatedIdentifier(
                    relation_type="same_as",
                    identifier_type=key,
                    value=value,
                    url=value if value.startswith("http") else None,
                    provenance=[provenance(source, "ids", value, note=key)],
                )
            )

    for referenced in payload.get("referenced_works", []) or []:
        if not isinstance(referenced, str) or not referenced.strip():
            continue
        parsed.append(
            RelatedIdentifier(
                relation_type="references",
                identifier_type="openalex",
                value=referenced.split("/")[-1],
                url=referenced,
                provenance=[provenance(source, "referenced_works", referenced, note="references")],
            )
        )
    return parsed
