from __future__ import annotations

from urllib.parse import urlparse

from app.connectors.base import BaseConnector
from app.connectors.common import make_identifier, provenance
from app.core.config import Settings
from app.models.domain import FullTextCandidate, Organization, Person, Publication, RelatedIdentifier, SourceResult
from app.sources.types import SourceCategory


class UnpaywallConnector(BaseConnector):
    source_name = "unpaywall"
    source_category = SourceCategory.comparison

    async def fetch(self, doi: str, client, settings: Settings, context: dict | None = None) -> SourceResult:
        if not _is_valid_email_config(settings.unpaywall_email):
            return SourceResult(
                source=self.source_name,
                source_category=self.source_category.value,
                status="skipped",
                warnings=[
                    "Unpaywall skipped: set UNPAYWALL_EMAIL in .env to a real email address to enable this source.",
                ],
            )

        url = f"{settings.unpaywall_base_url}/{doi}"
        params = {"email": settings.unpaywall_email}
        response = await client.get(url, params=params)
        response.raise_for_status()
        payload = response.json()
        return self.parse_payload(payload)

    def parse_payload(self, payload: dict) -> SourceResult:
        source = self.source_name
        title = payload.get("title")
        journal_name = payload.get("journal_name")
        year_value = payload.get("year")
        publication_year = year_value if isinstance(year_value, int) else None
        genre = payload.get("genre")
        doi_url = payload.get("doi_url")
        best_oa_location = payload.get("best_oa_location") or {}
        oa_status = payload.get("oa_status")
        is_oa = payload.get("is_oa")
        open_access_status = None
        if isinstance(oa_status, str) and oa_status.strip():
            open_access_status = oa_status.strip()
        elif isinstance(is_oa, bool):
            open_access_status = "open" if is_oa else "closed"

        open_access_url = _best_oa_url(best_oa_location)
        license_value = _optional_str(best_oa_location.get("license"))
        publisher = _optional_str(payload.get("publisher"))
        genre_value = genre if isinstance(genre, str) else None
        journal_value = journal_name if isinstance(journal_name, str) else None
        title_value = title if isinstance(title, str) else None
        keywords = _collect_keywords(payload)
        subjects = _collect_subjects(payload)
        abstract = _optional_str(payload.get("abstract"))
        related_identifiers = _related_identifiers(payload, source)

        publication = Publication(
            title=title_value,
            journal=journal_value,
            publisher=publisher,
            published_year=publication_year,
            publication_type=genre_value,
            abstract=abstract,
            open_access_status=open_access_status,
            open_access_url=open_access_url,
            license=license_value,
            record_status="open" if open_access_status and open_access_status != "closed" else "closed",
            is_retracted=None,
            related_identifiers=related_identifiers,
            subjects=subjects,
            keywords=keywords,
            url=doi_url if isinstance(doi_url, str) else None,
            provenance=[
                provenance(source, "title", title_value),
                provenance(source, "journal", journal_value),
                provenance(source, "published_year", str(publication_year) if publication_year else None),
            ],
        )

        authors: list[Person] = []
        organizations: list[Organization] = []
        for raw_author in payload.get("z_authors", []):
            parsed_name = _parse_author_name(raw_author)
            if not parsed_name:
                continue
            authors.append(
                Person(
                    full_name=parsed_name,
                    provenance=[provenance(source, "z_authors", parsed_name)],
                )
            )

        identifiers = []
        payload_doi = payload.get("doi")
        if isinstance(payload_doi, str) and payload_doi:
            identifiers.append(make_identifier(source, "doi", payload_doi, "doi", doi_url if isinstance(doi_url, str) else None))
        payload_pmid = payload.get("pmid")
        if payload_pmid is not None and str(payload_pmid).strip():
            identifiers.append(make_identifier(source, "pmid", str(payload_pmid), "pmid"))
        payload_pmcid = payload.get("pmcid")
        if payload_pmcid is not None and str(payload_pmcid).strip():
            identifiers.append(make_identifier(source, "pmcid", str(payload_pmcid), "pmcid"))

        full_text_candidates = _parse_unpaywall_candidates(payload, source)

        return SourceResult(
            source=source,
            source_category=self.source_category.value,
            status="success",
            publication=publication,
            authors=authors,
            organizations=organizations,
            identifiers=identifiers,
            full_text_candidates=full_text_candidates,
            raw=payload,
        )


def _is_valid_email_config(email: str | None) -> bool:
    if not email:
        return False
    lower = email.lower().strip()
    if "replace-with-email" in lower:
        return False
    if lower.endswith("@example.com"):
        return False
    return "@" in lower and "." in lower.split("@")[-1]


def _parse_author_name(raw_author: object) -> str | None:
    if isinstance(raw_author, str):
        cleaned = raw_author.strip()
        return cleaned if cleaned else None

    if not isinstance(raw_author, dict):
        return None

    for key in ("name", "raw_author_name", "display_name"):
        value = raw_author.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()

    given = raw_author.get("given")
    family = raw_author.get("family")
    parts = [part.strip() for part in [given, family] if isinstance(part, str) and part.strip()]
    if parts:
        return " ".join(parts)
    return None


def _optional_str(value: object) -> str | None:
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def _best_oa_url(best_oa_location: dict) -> str | None:
    if not isinstance(best_oa_location, dict):
        return None
    for key in ("url", "url_for_pdf", "url_for_landing_page"):
        value = best_oa_location.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _collect_keywords(payload: dict) -> list[str]:
    values: list[str] = []
    for key in ("keywords",):
        raw = payload.get(key)
        if isinstance(raw, list):
            for item in raw:
                if isinstance(item, str) and item.strip():
                    values.append(item.strip())
    return sorted(set(values))


def _collect_subjects(payload: dict) -> list[str]:
    values: list[str] = []
    raw = payload.get("genres")
    if isinstance(raw, list):
        for item in raw:
            if isinstance(item, str) and item.strip():
                values.append(item.strip())
    return sorted(set(values))


def _related_identifiers(payload: dict, source: str) -> list[RelatedIdentifier]:
    related: list[RelatedIdentifier] = []
    pmid = payload.get("pmid")
    if pmid is not None and str(pmid).strip():
        related.append(
            RelatedIdentifier(
                relation_type="same_as",
                identifier_type="pmid",
                value=str(pmid),
                provenance=[provenance(source, "pmid", str(pmid), note="same_as")],
            )
        )
    pmcid = payload.get("pmcid")
    if pmcid is not None and str(pmcid).strip():
        related.append(
            RelatedIdentifier(
                relation_type="same_as",
                identifier_type="pmcid",
                value=str(pmcid),
                provenance=[provenance(source, "pmcid", str(pmcid), note="same_as")],
            )
        )
    return related


def _parse_unpaywall_candidates(payload: dict, source: str) -> list[FullTextCandidate]:
    candidates: list[FullTextCandidate] = []
    seen: set[str] = set()

    best = payload.get("best_oa_location")
    if isinstance(best, dict):
        _append_unpaywall_location(candidates, seen, best, source, is_best=True)

    for location in payload.get("oa_locations", []) or []:
        if isinstance(location, dict):
            _append_unpaywall_location(candidates, seen, location, source, is_best=False)

    return candidates


def _append_unpaywall_location(
    candidates: list[FullTextCandidate],
    seen: set[str],
    location: dict,
    source: str,
    is_best: bool,
) -> None:
    license_value = _optional_str(location.get("license"))
    version = _optional_str(location.get("version"))
    host_type = _optional_str(location.get("host_type"))
    if host_type == "repository":
        host_label = "repository"
    elif host_type == "publisher":
        host_label = "publisher"
    else:
        host_label = None

    url_pdf = _optional_str(location.get("url_for_pdf"))
    url_landing = _optional_str(location.get("url_for_landing_page")) or _optional_str(location.get("url"))

    if url_pdf:
        key = f"pdf::{url_pdf.lower()}"
        if key not in seen:
            seen.add(key)
            candidates.append(
                FullTextCandidate(
                    id=f"{source}:pdf:{len(candidates)}",
                    source=source,
                    source_category=SourceCategory.comparison.value,
                    url=url_pdf,
                    label="Unpaywall PDF",
                    link_type="pdf",
                    format="pdf",
                    access_status="open",
                    is_primary_from_source=is_best,
                    host_type=host_label,
                    version=version,
                    license=license_value,
                    notes=["Reported by Unpaywall OA location."],
                    provenance=[provenance(source, "oa_locations.url_for_pdf", url_pdf)],
                    raw_fields={"host_type": host_type, "is_best": is_best},
                )
            )

    if url_landing:
        link_type = "repository_landing" if host_type == "repository" else "publisher_landing" if host_type == "publisher" else "landing_page"
        key = f"landing::{url_landing.lower()}"
        if key not in seen:
            seen.add(key)
            candidates.append(
                FullTextCandidate(
                    id=f"{source}:landing:{len(candidates)}",
                    source=source,
                    source_category=SourceCategory.comparison.value,
                    url=url_landing,
                    label="Unpaywall landing page",
                    link_type=link_type,
                    access_status="likely_open",
                    is_primary_from_source=is_best and not url_pdf,
                    host_type=host_label,
                    version=version,
                    license=license_value,
                    notes=["Reported by Unpaywall OA location metadata."],
                    provenance=[provenance(source, "oa_locations.url_for_landing_page", url_landing)],
                    raw_fields={"host_type": host_type, "is_best": is_best},
                )
            )

        pmc_pdf_url = _pmc_pdf_from_landing(url_landing)
        if pmc_pdf_url:
            pdf_key = f"pdf::{pmc_pdf_url.lower()}"
            if pdf_key not in seen:
                seen.add(pdf_key)
                candidates.append(
                    FullTextCandidate(
                        id=f"{source}:pmc-pdf:{len(candidates)}",
                        source=source,
                        source_category=SourceCategory.comparison.value,
                        url=pmc_pdf_url,
                        label="PMC PDF (derived)",
                        link_type="pdf",
                        format="pdf",
                        access_status="open",
                        is_primary_from_source=False,
                        host_type="repository",
                        version=version,
                        license=license_value,
                        notes=["Derived direct PDF candidate from PMC landing page URL."],
                        provenance=[provenance(source, "oa_locations.url_for_landing_page", url_landing, note="derived_pmc_pdf")],
                        raw_fields={"host_type": host_type, "derived": True},
                    )
                )


def _pmc_pdf_from_landing(url: str) -> str | None:
    parsed = urlparse(url)
    host = parsed.netloc.lower()
    path = parsed.path
    if "ncbi.nlm.nih.gov" not in host:
        return None
    marker = "/pmc/articles/"
    if marker not in path:
        return None
    suffix = path.split(marker, maxsplit=1)[-1].strip("/")
    if not suffix:
        return None
    article_id = suffix.split("/")[0]
    return f"https://www.ncbi.nlm.nih.gov/pmc/articles/{article_id}/pdf/"
