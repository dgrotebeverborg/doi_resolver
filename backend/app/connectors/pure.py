from __future__ import annotations

import re

from app.connectors.base import BaseConnector
from app.connectors.common import make_identifier, provenance
from app.core.config import Settings
from app.models.domain import Identifier, Organization, Person, Publication, SourceResult
from app.sources.types import SourceCategory


class PureConnector(BaseConnector):
    source_name = "pure"
    source_category = SourceCategory.comparison

    async def fetch(self, doi: str, client, settings: Settings, context: dict | None = None) -> SourceResult:
        if not settings.pure_base_url or not settings.pure_apikey:
            return SourceResult(
                source=self.source_name,
                source_category=self.source_category.value,
                status="skipped",
                warnings=["PURE skipped: set PURE_BASE_URL and PURE_APIKEY in backend/.env to enable this source."],
            )

        base_url = settings.pure_base_url.rstrip("/")
        headers = {"api-key": settings.pure_apikey, "Accept": "application/json"}
        payload, auth_failed = await _fetch_first_payload(base_url, doi, client, headers)
        if auth_failed and not payload:
            return SourceResult(
                source=self.source_name,
                source_category=self.source_category.value,
                status="error",
                error="PURE authentication failed (HTTP 401/403).",
                error_type="http_error",
                warnings=["PURE credentials were rejected for tested endpoint paths. Check PURE_BASE_URL and PURE_APIKEY."],
            )
        return self.parse_payload(payload, doi)

    def parse_payload(self, payload: dict, doi: str) -> SourceResult:
        source = self.source_name
        records = _extract_records(payload)
        if not records:
            return SourceResult(
                source=source,
                source_category=self.source_category.value,
                status="success",
                warnings=["PURE returned no records for this DOI."],
                raw=payload,
            )

        item = _best_record_for_doi(records, doi) or records[0]
        publication = _parse_publication(item, source)
        authors = _parse_authors(item, source)
        organizations = _parse_organizations(item, source, authors)
        identifiers = _parse_identifiers(item, source)

        if publication is None and not authors and not organizations and not identifiers:
            return SourceResult(
                source=source,
                source_category=self.source_category.value,
                status="success",
                warnings=["PURE record found but no normalized publication/entity fields could be extracted."],
                raw=payload,
            )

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


async def _fetch_first_payload(base_url: str, doi: str, client, headers: dict[str, str]) -> tuple[dict, bool]:
    auth_failed = False
    last_successful_body: dict = {}
    doi_suffix = doi.split("/", maxsplit=1)[1] if "/" in doi else doi
    search_terms = [
        doi,
        f"https://doi.org/{doi}",
        f"doi:{doi}",
        doi_suffix,
        f"\"{doi}\"",
        f"\"{doi_suffix}\"",
    ]
    param_candidates = [
        {"q": doi, "size": 25},
        {"q": f"https://doi.org/{doi}", "size": 25},
        {"q": f"doi:{doi}", "size": 25},
        {"q": doi_suffix, "size": 25},
    ]

    for url in _build_url_candidates(base_url):
        search_url = _build_search_url(url)
        if search_url:
            for search_string in search_terms:
                response = await client.post(
                    search_url,
                    headers={**headers, "Content-Type": "application/json"},
                    json={"searchString": search_string, "size": 50, "offset": 0},
                    follow_redirects=True,
                )
                if response.status_code in {401, 403}:
                    auth_failed = True
                    continue
                if response.status_code in {404, 405, 422}:
                    continue
                if response.status_code >= 400:
                    continue
                try:
                    body = response.json()
                except ValueError:
                    continue
                if isinstance(body, dict):
                    last_successful_body = body
                    if _payload_has_records(body):
                        return body, auth_failed

        for params in param_candidates:
            response = await client.get(url, headers=headers, params=params, follow_redirects=True)
            if response.status_code in {401, 403}:
                auth_failed = True
                continue
            if response.status_code in {404, 405, 422}:
                continue
            if response.status_code >= 400:
                continue
            try:
                body = response.json()
            except ValueError:
                continue
            if isinstance(body, dict):
                last_successful_body = body
                if _payload_has_records(body):
                    return body, auth_failed

        # Fallback: some PURE installations do not resolve full DOI in `q`, but DOI can still
        # be present in broader result sets. Scan a bounded window for an exact DOI occurrence.
        fallback = await _fetch_by_bounded_doi_scan(url, doi, client, headers)
        if fallback:
            return fallback, auth_failed
    return last_successful_body, auth_failed


def _build_url_candidates(base_url: str) -> list[str]:
    normalized = base_url.rstrip("/")
    suffix = normalized.lower()
    if suffix.endswith("/research-outputs"):
        return [normalized]
    if suffix.endswith("/ws/api"):
        return [f"{normalized}/research-outputs", normalized]
    return [
        f"{normalized}/ws/api/research-outputs",
        f"{normalized}/research-outputs",
        normalized,
    ]


def _build_search_url(research_output_url: str) -> str | None:
    normalized = research_output_url.rstrip("/")
    if normalized.endswith("/research-outputs"):
        return f"{normalized}/search"
    return None


def _extract_records(payload: dict) -> list[dict]:
    for key in ("items", "results", "entries"):
        values = payload.get(key)
        if isinstance(values, list):
            return [item for item in values if isinstance(item, dict)]
    if payload and any(key in payload for key in ("title", "titles", "contributors", "authors", "persons")):
        return [payload]
    return []


def _payload_has_records(payload: dict) -> bool:
    return len(_extract_records(payload)) > 0


async def _fetch_by_bounded_doi_scan(url: str, doi: str, client, headers: dict[str, str]) -> dict | None:
    prefix = doi.split("/", maxsplit=1)[0] if "/" in doi else doi
    tail = doi.split("/")[-1]
    tokens = [prefix, tail]
    seen: set[str] = set()
    for token in tokens:
        if not token or token in seen:
            continue
        seen.add(token)
        for offset in (0, 100, 200, 300, 400):
            response = await client.get(
                url,
                headers=headers,
                params={"q": token, "size": 100, "offset": offset},
                follow_redirects=True,
            )
            if response.status_code >= 400:
                break
            try:
                body = response.json()
            except ValueError:
                break
            if not isinstance(body, dict):
                break
            records = _extract_records(body)
            if not records:
                break
            for record in records:
                if _record_contains_doi(record, doi):
                    return {"count": 1, "pageInformation": {"offset": 0, "size": 1}, "items": [record]}
    return None


def _record_contains_doi(record: dict, doi: str) -> bool:
    target = doi.strip().lower()
    for value in _iter_string_values(record):
        extracted = _extract_doi_value(value)
        if extracted == target:
            return True
    return False


def _iter_string_values(node: object):
    if isinstance(node, str):
        yield node
        return
    if isinstance(node, dict):
        for value in node.values():
            yield from _iter_string_values(value)
        return
    if isinstance(node, list):
        for item in node:
            yield from _iter_string_values(item)


def _best_record_for_doi(records: list[dict], doi: str) -> dict | None:
    target = doi.strip().lower()
    for record in records:
        for identifier in _record_identifier_values(record):
            if identifier == target:
                return record
    return None


def _record_identifier_values(record: dict) -> list[str]:
    values = set()
    for key in ("doi", "DOI"):
        value = _to_str(record.get(key))
        if value:
            extracted = _extract_doi_value(value)
            if extracted:
                values.add(extracted)

    identifiers = record.get("identifiers")
    if isinstance(identifiers, list):
        for item in identifiers:
            if not isinstance(item, dict):
                continue
            value = _to_str(item.get("value"))
            if value:
                extracted = _extract_doi_value(value)
                if extracted:
                    values.add(extracted)

    for raw in _iter_string_values(record):
        extracted = _extract_doi_value(raw)
        if extracted:
            values.add(extracted)
    return sorted(values)


def _extract_doi_value(value: str) -> str | None:
    candidate = value.strip().lower()
    if not candidate:
        return None
    if candidate.startswith("https://doi.org/"):
        candidate = candidate.replace("https://doi.org/", "", 1)
    if candidate.startswith("http://doi.org/"):
        candidate = candidate.replace("http://doi.org/", "", 1)
    if candidate.startswith("doi:"):
        candidate = candidate.replace("doi:", "", 1)
    match = re.search(r"(10\.\d{4,9}/[-._;()/:a-z0-9]+)", candidate)
    if not match:
        return None
    return match.group(1).rstrip(".,;)")


def _parse_authors(item: dict, source: str) -> list[Person]:
    people = item.get("contributors") or item.get("authors") or item.get("persons") or item.get("personAssociations") or []
    if not isinstance(people, list):
        return []
    authors: list[Person] = []
    for person in people:
        if not isinstance(person, dict):
            continue
        name = _to_str(person.get("name")) or _to_str(person.get("fullName")) or _to_str(person.get("displayName")) or _to_str(person.get("externalName"))
        if not name:
            first = _to_str(person.get("firstName"))
            last = _to_str(person.get("lastName")) or _to_str(person.get("familyName"))
            name = " ".join([part for part in (first, last) if part]) or None
        if not name:
            continue

        affiliations = _extract_affiliations(person)
        identifiers: list[Identifier] = []
        orcid = _extract_orcid(person)
        if orcid:
            identifiers.append(make_identifier(source, "orcid", orcid, "person.orcid", f"https://orcid.org/{orcid}"))

        authors.append(
            Person(
                full_name=name,
                identifiers=identifiers,
                affiliations=affiliations,
                provenance=[provenance(source, "authors", name)],
            )
        )
    return authors


def _parse_organizations(item: dict, source: str, authors: list[Person]) -> list[Organization]:
    names = set()
    for author in authors:
        for aff in author.affiliations:
            names.add(aff)

    org_nodes = item.get("organizations") or item.get("organisations") or []
    if isinstance(org_nodes, list):
        for org in org_nodes:
            if isinstance(org, dict):
                org_name = _to_str(org.get("name")) or _to_str(org.get("title"))
                if org_name:
                    names.add(org_name)

    return [
        Organization(
            name=name,
            linked_authors=[author.full_name for author in authors if name in author.affiliations],
            provenance=[provenance(source, "organizations", name)],
        )
        for name in sorted(names)
    ]


def _parse_identifiers(item: dict, source: str) -> list[Identifier]:
    identifiers: list[Identifier] = []
    doi = _to_str(item.get("doi")) or _to_str(item.get("DOI"))
    if doi:
        identifiers.append(make_identifier(source, "doi", doi.lower(), "doi", f"https://doi.org/{doi.lower()}"))
    pure_id = _to_str(item.get("uuid")) or _to_str(item.get("id"))
    if pure_id:
        identifiers.append(make_identifier(source, "pure_id", pure_id, "id"))
    return identifiers


def _parse_publication(item: dict, source: str) -> Publication | None:
    title = _to_str(item.get("title"))
    journal = _to_str(item.get("hostPublicationTitle")) or _journal_title(item.get("journalAssociation"))
    publisher = _to_str(item.get("publisher"))
    publication_type = _to_str(item.get("type"))
    year = _extract_publication_year(item)
    volume = _to_str(item.get("volume"))
    issue = _to_str(item.get("journalNumber"))
    pages = _to_str(item.get("pages"))
    language = _to_str(item.get("language"))
    abstract = _clean_abstract(_to_str(item.get("abstract")))
    oa_status, license_value = _extract_oa_and_license(item.get("electronicVersions"))

    if not any([title, journal, publisher, publication_type, year, volume, issue, pages, language, abstract]):
        return None
    return Publication(
        title=title,
        journal=journal,
        publisher=publisher,
        publication_type=publication_type,
        published_year=year,
        volume=volume,
        issue=issue,
        pages=pages,
        language=language,
        abstract=abstract,
        open_access_status=oa_status,
        license=license_value,
        provenance=[
            provenance(source, "title", title),
            provenance(source, "hostPublicationTitle", journal),
            provenance(source, "publisher", publisher),
            provenance(source, "language", language),
            provenance(source, "abstract", abstract),
        ],
    )


def _extract_affiliations(person: dict) -> list[str]:
    values: list[str] = []
    for key in ("affiliation", "affiliations", "organisation", "organization", "institution"):
        raw = person.get(key)
        if isinstance(raw, str) and raw.strip():
            values.append(raw.strip())
        if isinstance(raw, dict):
            name = _to_str(raw.get("name")) or _to_str(raw.get("title"))
            if name:
                values.append(name)
        if isinstance(raw, list):
            for item in raw:
                if isinstance(item, str) and item.strip():
                    values.append(item.strip())
                elif isinstance(item, dict):
                    name = _to_str(item.get("name")) or _to_str(item.get("title"))
                    if name:
                        values.append(name)
    return sorted(set(values))


def _extract_orcid(person: dict) -> str | None:
    candidate_keys = ("orcid", "orcidId", "orcid_id")
    for key in candidate_keys:
        value = _to_str(person.get(key))
        if value:
            return value.split("/")[-1]
    ids = person.get("identifiers")
    if isinstance(ids, list):
        for item in ids:
            if not isinstance(item, dict):
                continue
            id_type = _to_str(item.get("type")) or _to_str(item.get("idType"))
            value = _to_str(item.get("value"))
            if id_type and value and id_type.lower() == "orcid":
                return value.split("/")[-1]
    return None


def _to_str(value: object) -> str | None:
    if isinstance(value, str) and value.strip():
        return value.strip()
    if isinstance(value, dict):
        first = value.get("firstName")
        last = value.get("lastName")
        if isinstance(first, str) or isinstance(last, str):
            full = " ".join(part.strip() for part in (first, last) if isinstance(part, str) and part.strip())
            if full:
                return full
        for key in ("value", "text", "en_US", "en_GB", "en"):
            nested = value.get(key)
            if isinstance(nested, str) and nested.strip():
                return nested.strip()
        title = value.get("title")
        if isinstance(title, str) and title.strip():
            return title.strip()
        term = value.get("term")
        if isinstance(term, dict):
            for key in ("en_GB", "en_US", "en"):
                nested = term.get(key)
                if isinstance(nested, str) and nested.strip():
                    return nested.strip()
    return None


def _extract_publication_year(item: dict) -> int | None:
    statuses = item.get("publicationStatuses")
    if isinstance(statuses, list):
        for status in statuses:
            if not isinstance(status, dict):
                continue
            year = _extract_year_from_status(status)
            if year:
                return year
    for key in ("publicationYear", "year"):
        value = item.get(key)
        if isinstance(value, int):
            return value
        if isinstance(value, str) and value.isdigit():
            return int(value)
    return None


def _extract_year_from_status(status: dict) -> int | None:
    date_obj = status.get("publicationDate") or {}
    if isinstance(date_obj, dict):
        year = date_obj.get("year")
        if isinstance(year, int):
            return year
        if isinstance(year, str) and year.isdigit():
            return int(year)
    return None


def _clean_abstract(text: str | None) -> str | None:
    if not text:
        return None
    if "<" not in text and ">" not in text:
        return text
    stripped = re.sub(r"<[^>]+>", " ", text)
    return " ".join(stripped.split()).strip() or None


def _journal_title(journal_association: object) -> str | None:
    if not isinstance(journal_association, dict):
        return None
    title_obj = journal_association.get("title")
    if isinstance(title_obj, dict):
        if isinstance(title_obj.get("title"), str) and title_obj.get("title").strip():
            return title_obj.get("title").strip()
    return None


def _extract_oa_and_license(electronic_versions: object) -> tuple[str | None, str | None]:
    if not isinstance(electronic_versions, list):
        return None, None
    for item in electronic_versions:
        if not isinstance(item, dict):
            continue
        access = _to_str(item.get("accessType"))
        license_value = _to_str(item.get("licenseType"))
        if access:
            lower = access.lower()
            if "open" in lower:
                return "open", license_value
            if "closed" in lower or "restricted" in lower:
                return "closed", license_value
    return None, None
