from __future__ import annotations

from app.connectors.base import BaseConnector
from app.connectors.common import make_identifier, provenance
from app.core.config import Settings
from app.models.domain import Organization, Person, Publication, RelatedIdentifier, SourceResult
from app.sources.types import SourceCategory


class DataCiteConnector(BaseConnector):
    source_name = "datacite"
    source_category = SourceCategory.comparison

    async def fetch(self, doi: str, client, settings: Settings, context: dict | None = None) -> SourceResult:
        url = f"{settings.datacite_base_url}/dois/{doi}"
        response = await client.get(url)
        response.raise_for_status()
        payload = response.json()
        return self.parse_payload(payload)

    def parse_payload(self, payload: dict) -> SourceResult:
        source = self.source_name
        data = payload.get("data") or {}
        attributes = data.get("attributes") or {}
        title = _first_title(attributes.get("titles"))
        publication_type = _optional_str(attributes.get("types", {}).get("resourceTypeGeneral")) or _optional_str(
            attributes.get("types", {}).get("resourceType")
        )
        year = _to_int(attributes.get("publicationYear"))
        published = _optional_str(attributes.get("published"))
        publisher = _optional_str(attributes.get("publisher"))
        language = _optional_str(attributes.get("language"))
        abstract = _find_description(attributes.get("descriptions"), "Abstract")
        keywords = _subject_list(attributes.get("subjects"))
        related_identifiers = _parse_related_identifiers(attributes.get("relatedIdentifiers"), source)
        status, is_retracted, status_notes = _derive_status(attributes)

        publication = Publication(
            title=title,
            journal=None,
            publisher=publisher,
            published_year=year,
            published_date=published,
            publication_type=publication_type,
            language=language,
            abstract=abstract,
            keywords=keywords,
            related_identifiers=related_identifiers,
            record_status=status,
            is_retracted=is_retracted,
            status_notes=status_notes,
            url=_optional_str(attributes.get("url")),
            provenance=[
                provenance(source, "title", title),
                provenance(source, "publisher", publisher),
                provenance(source, "publication_type", publication_type),
            ],
        )

        authors: list[Person] = []
        organizations: list[Organization] = []
        for creator in attributes.get("creators", []):
            if not isinstance(creator, dict):
                continue
            name = _creator_name(creator)
            if not name:
                continue

            identifiers = []
            for name_identifier in creator.get("nameIdentifiers", []) or []:
                if not isinstance(name_identifier, dict):
                    continue
                scheme = _optional_str(name_identifier.get("nameIdentifierScheme")) or "unknown"
                value = _optional_str(name_identifier.get("nameIdentifier"))
                if not value:
                    continue
                identifier_type = scheme.lower().replace(" ", "_")
                normalized_value = value.split("/")[-1] if identifier_type == "orcid" else value
                identifiers.append(make_identifier(source, identifier_type, normalized_value, "creator.nameIdentifiers", value))

            affiliations = []
            for affiliation in creator.get("affiliation", []) or []:
                affiliation_name = _affiliation_name(affiliation)
                if not affiliation_name:
                    continue
                affiliations.append(affiliation_name)
                org_identifiers = _affiliation_identifiers(affiliation, source)
                organizations.append(
                    Organization(
                        name=affiliation_name,
                        identifiers=org_identifiers,
                        provenance=[provenance(source, "creator.affiliation", affiliation_name, note=f"creator={name}")],
                    )
                )

            authors.append(
                Person(
                    full_name=name,
                    given_name=_optional_str(creator.get("givenName")),
                    family_name=_optional_str(creator.get("familyName")),
                    identifiers=identifiers,
                    affiliations=affiliations,
                    name_variants=[name],
                    provenance=[provenance(source, "creator", name)],
                )
            )

        identifiers = []
        doi_value = _optional_str(attributes.get("doi"))
        if doi_value:
            identifiers.append(make_identifier(source, "doi", doi_value.lower(), "doi", f"https://doi.org/{doi_value}"))
        for alt in attributes.get("alternateIdentifiers", []) or []:
            if not isinstance(alt, dict):
                continue
            value = _optional_str(alt.get("alternateIdentifier"))
            if not value:
                continue
            alt_type = (_optional_str(alt.get("alternateIdentifierType")) or "alternate").lower().replace(" ", "_")
            identifiers.append(make_identifier(source, alt_type, value, "alternateIdentifiers"))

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


def _optional_str(value: object) -> str | None:
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def _first_title(titles: list | None) -> str | None:
    if not isinstance(titles, list):
        return None
    for item in titles:
        if isinstance(item, dict):
            title = _optional_str(item.get("title"))
            if title:
                return title
    return None


def _creator_name(creator: dict) -> str | None:
    direct = _optional_str(creator.get("name"))
    if direct:
        return direct
    given = _optional_str(creator.get("givenName"))
    family = _optional_str(creator.get("familyName"))
    parts = [part for part in [given, family] if part]
    return " ".join(parts) if parts else None


def _affiliation_name(affiliation: object) -> str | None:
    if isinstance(affiliation, str):
        return _optional_str(affiliation)
    if not isinstance(affiliation, dict):
        return None
    for key in ("name", "affiliation", "literal"):
        value = _optional_str(affiliation.get(key))
        if value:
            return value
    return None


def _affiliation_identifiers(affiliation: object, source: str) -> list:
    if not isinstance(affiliation, dict):
        return []
    identifiers = []
    identifier_value = _optional_str(affiliation.get("affiliationIdentifier"))
    if not identifier_value:
        return identifiers
    scheme = (_optional_str(affiliation.get("affiliationIdentifierScheme")) or "").lower()
    if "ror" in scheme:
        identifiers.append(
            make_identifier(source, "ror", identifier_value.split("/")[-1], "creator.affiliationIdentifier", identifier_value)
        )
    else:
        identifiers.append(make_identifier(source, "organization_id", identifier_value, "creator.affiliationIdentifier"))
    return identifiers


def _find_description(descriptions: list | None, target_type: str) -> str | None:
    if not isinstance(descriptions, list):
        return None
    fallback = None
    for item in descriptions:
        if not isinstance(item, dict):
            continue
        text = _optional_str(item.get("description"))
        if not text:
            continue
        description_type = _optional_str(item.get("descriptionType"))
        if description_type and description_type.lower() == target_type.lower():
            return text
        if fallback is None:
            fallback = text
    return fallback


def _subject_list(subjects: list | None) -> list[str]:
    if not isinstance(subjects, list):
        return []
    values: list[str] = []
    for item in subjects:
        if isinstance(item, str):
            value = _optional_str(item)
            if value:
                values.append(value)
            continue
        if isinstance(item, dict):
            value = _optional_str(item.get("subject"))
            if value:
                values.append(value)
    return sorted(set(values))


def _to_int(value: object) -> int | None:
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.isdigit():
        return int(value)
    return None


def _parse_related_identifiers(related: list | None, source: str) -> list[RelatedIdentifier]:
    if not isinstance(related, list):
        return []
    parsed = []
    for item in related:
        if not isinstance(item, dict):
            continue
        relation_type = _optional_str(item.get("relationType"))
        identifier_type = _optional_str(item.get("relatedIdentifierType"))
        value = _optional_str(item.get("relatedIdentifier"))
        if not relation_type or not identifier_type or not value:
            continue
        url = None
        if identifier_type.lower() == "doi":
            url = f"https://doi.org/{value}"
        parsed.append(
            RelatedIdentifier(
                relation_type=relation_type,
                identifier_type=identifier_type.lower(),
                value=value,
                url=url,
                provenance=[provenance(source, "relatedIdentifiers", value, note=relation_type)],
            )
        )
    return parsed


def _derive_status(attributes: dict) -> tuple[str | None, bool | None, list[str]]:
    state = _optional_str(attributes.get("state"))
    related_identifiers = attributes.get("relatedIdentifiers", []) or []
    notes = []
    is_retracted = None
    if state:
        notes.append(f"DataCite state: {state}")

    for item in related_identifiers:
        if not isinstance(item, dict):
            continue
        relation = (_optional_str(item.get("relationType")) or "").lower()
        if "retract" in relation:
            is_retracted = True
            notes.append(f"Retraction relation detected: {relation}")
    if is_retracted is None and state:
        is_retracted = state.lower() in {"withdrawn", "deprecated"}

    status = state.lower() if state else None
    return status, is_retracted, notes
