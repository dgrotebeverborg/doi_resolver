from __future__ import annotations

import asyncio
from collections.abc import Iterable
from datetime import date
import re
from urllib.parse import unquote, urlparse

import httpx

from app.connectors.pure import PureConnector
from app.core.config import Settings
from app.models.domain import SourceResult
from app.schemas.pure import (
    PureAttachPdfRequest,
    PureAttachPdfResponse,
    PureEnrichmentDryRunRequest,
    PureEnrichmentDryRunResponse,
    PureEnrichmentUpdateRequest,
    PureEnrichmentUpdateResponse,
    PureMatchedEntity,
    PurePdfAttempt,
    PureSkippedEntity,
    PureSelectedFullTextCandidate,
    PureSelectedIdentifier,
    PureUpdatePlanPayload,
)
from app.utils.doi import normalize_doi


class PureEnrichmentService:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.connector = PureConnector()

    async def dry_run(self, request: PureEnrichmentDryRunRequest) -> PureEnrichmentDryRunResponse:
        self._validate_pure_config()
        normalized_doi = normalize_doi(request.doi)
        timeout = httpx.Timeout(
            timeout=self.settings.pure_pdf_transfer_timeout_seconds,
            connect=min(20.0, self.settings.pure_pdf_transfer_timeout_seconds),
            read=self.settings.pure_pdf_transfer_timeout_seconds,
            write=self.settings.pure_pdf_transfer_timeout_seconds,
        )
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            pure_result = await self.connector.fetch(normalized_doi, client, self.settings, context=None)
            return await self._build_plan(request, normalized_doi, pure_result, client)

    async def update(self, request: PureEnrichmentUpdateRequest) -> PureEnrichmentUpdateResponse:
        self._validate_pure_config()
        normalized_doi = normalize_doi(request.doi)
        timeout = httpx.Timeout(self.settings.request_timeout_seconds)
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            pure_result = await self.connector.fetch(normalized_doi, client, self.settings, context=None)
            plan = await self._build_plan(request, normalized_doi, pure_result, client)
            warnings = list(plan.warnings)
            skipped = list(plan.skipped)

            records = _extract_records(pure_result.raw or {})
            record = records[0] if records else {}
            pure_uuid = request.pure_uuid or _to_text(record.get("uuid"))
            if not pure_uuid:
                return PureEnrichmentUpdateResponse(
                    doi=normalized_doi,
                    updated=False,
                    added_identifiers=0,
                    added_full_text_candidates=0,
                    warnings=[*warnings, "No PURE research-output UUID found for DOI; update skipped."],
                    skipped=skipped,
                )

            base_url = self.settings.pure_base_url.rstrip("/")
            headers = {"api-key": self.settings.pure_apikey, "Accept": "application/json", "Content-Type": "application/json"}
            target_url = f"{base_url}/research-outputs/{pure_uuid}"
            get_response = await client.get(target_url, headers=headers, follow_redirects=True)
            get_response.raise_for_status()
            full_record = get_response.json()

            changed_fields: list[str] = []
            updated_record = _apply_publication_updates(full_record, plan.payload.publication, changed_fields, warnings)
            added_identifiers = _apply_identifier_updates(updated_record, plan.payload.identifiers)
            added_full_text = _apply_full_text_candidate_updates(updated_record, plan.payload.full_text_candidates)
            added_persons = _apply_contributor_updates(updated_record, plan.payload.persons)
            added_orgs = _apply_organization_updates(updated_record, plan.payload.organizations)

            if (
                not changed_fields
                and added_identifiers == 0
                and added_full_text == 0
                and added_persons == 0
                and added_orgs == 0
            ):
                return PureEnrichmentUpdateResponse(
                    doi=normalized_doi,
                    pure_uuid=pure_uuid,
                    updated=False,
                    added_identifiers=0,
                    added_full_text_candidates=0,
                    warnings=[*warnings, "No effective changes to apply."],
                    skipped=skipped,
                )

            put_response = await client.put(target_url, headers=headers, json=updated_record, follow_redirects=True)
            put_response.raise_for_status()

            return PureEnrichmentUpdateResponse(
                doi=normalized_doi,
                pure_uuid=pure_uuid,
                updated=True,
                changed_fields=changed_fields,
                added_identifiers=added_identifiers,
                added_full_text_candidates=added_full_text,
                added_persons=added_persons,
                added_organizations=added_orgs,
                warnings=warnings,
                skipped=skipped,
            )

    async def attach_pdf(self, request: PureAttachPdfRequest) -> PureAttachPdfResponse:
        self._validate_pure_config()
        normalized_doi = normalize_doi(request.doi)
        skipped: list[PureSkippedEntity] = []
        warnings: list[str] = []
        attempts: list[PurePdfAttempt] = []
        selection_policy = "inclusive" if request.include_weak_pdf_candidates else "safe"

        candidates = _pick_attachable_pdf_candidates(
            request.full_text_candidates,
            skipped,
            include_weak=request.include_weak_pdf_candidates,
        )
        if not candidates:
            return PureAttachPdfResponse(
                doi=normalized_doi,
                attached=False,
                selection_policy=selection_policy,
                attempted_candidates=attempts,
                skipped=skipped,
                warnings=["No eligible open/likely-open PDF candidate selected for attachment."],
            )

        max_attempts = 4
        if len(candidates) > max_attempts:
            warnings.append(f"Trying top {max_attempts} PDF candidates (out of {len(candidates)} selected).")
            candidates = candidates[:max_attempts]

        timeout = httpx.Timeout(
            timeout=self.settings.pure_pdf_transfer_timeout_seconds,
            connect=min(20.0, self.settings.pure_pdf_transfer_timeout_seconds),
            read=self.settings.pure_pdf_transfer_timeout_seconds,
            write=self.settings.pure_pdf_transfer_timeout_seconds,
        )
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            pure_result = await self.connector.fetch(normalized_doi, client, self.settings, context=None)
            records = _extract_records(pure_result.raw or {})
            record = records[0] if records else {}
            pure_uuid = request.pure_uuid or _to_text(record.get("uuid"))
            if not pure_uuid:
                return PureAttachPdfResponse(
                    doi=normalized_doi,
                    attached=False,
                    selection_policy=selection_policy,
                    attempted_candidates=attempts,
                    skipped=skipped,
                    warnings=["No PURE research-output UUID found for DOI; PDF attach skipped."],
                )

            chosen_candidate: PureSelectedFullTextCandidate | None = None
            pdf_bytes: bytes | None = None
            filename: str | None = None
            for candidate in candidates:
                quality, _score = _score_pdf_candidate(candidate)
                preflight = await _preflight_pdf_candidate(client, candidate.url)
                if not preflight.ok:
                    attempts.append(
                        PurePdfAttempt(
                            url=candidate.url,
                            quality=quality,
                            outcome="skipped_preflight",
                            detail=preflight.detail,
                            http_status=preflight.http_status,
                            content_type=preflight.content_type,
                        )
                    )
                    warnings.append(f"{candidate.url} skipped: {preflight.detail}")
                    continue
                try:
                    pdf_bytes, filename = await _download_pdf_bytes(
                        client=client,
                        url=candidate.url,
                        max_bytes=self.settings.pure_pdf_max_bytes,
                    )
                    attempts.append(
                        PurePdfAttempt(
                            url=candidate.url,
                            quality=quality,
                            outcome="selected",
                            content_type=preflight.content_type,
                        )
                    )
                    chosen_candidate = candidate
                    break
                except ValueError as exc:
                    attempts.append(
                        PurePdfAttempt(
                            url=candidate.url,
                            quality=quality,
                            outcome="rejected",
                            detail=str(exc),
                            content_type=preflight.content_type,
                        )
                    )
                    warnings.append(f"{candidate.url} skipped: {exc}")
                except httpx.HTTPError as exc:
                    attempts.append(
                        PurePdfAttempt(
                            url=candidate.url,
                            quality=quality,
                            outcome="http_error",
                            detail=exc.__class__.__name__,
                        )
                    )
                    warnings.append(f"{candidate.url} skipped: network error ({exc.__class__.__name__}).")

            if not chosen_candidate or pdf_bytes is None or filename is None:
                return PureAttachPdfResponse(
                    doi=normalized_doi,
                    pure_uuid=pure_uuid,
                    attached=False,
                    selection_policy=selection_policy,
                    attempted_candidates=attempts,
                    skipped=skipped,
                    warnings=[
                        *warnings,
                        "No selected candidate returned a valid PDF binary. Choose another candidate or source.",
                    ],
                )

            file_ref = await _upload_pdf_to_pure(
                client=client,
                base_url=self.settings.pure_base_url.rstrip("/"),
                apikey=self.settings.pure_apikey or "",
                filename=filename,
                content=pdf_bytes,
            )

            base_url = self.settings.pure_base_url.rstrip("/")
            headers = {"api-key": self.settings.pure_apikey, "Accept": "application/json", "Content-Type": "application/json"}
            target_url = f"{base_url}/research-outputs/{pure_uuid}"
            get_response = await client.get(target_url, headers=headers, follow_redirects=True)
            get_response.raise_for_status()
            full_record = get_response.json()

            added = _apply_file_electronic_version_update(full_record, file_ref, chosen_candidate, filename)
            if added == 0:
                return PureAttachPdfResponse(
                    doi=normalized_doi,
                    pure_uuid=pure_uuid,
                    attached=False,
                    selection_policy=selection_policy,
                    selected_pdf_url=chosen_candidate.url,
                    uploaded_filename=filename,
                    attempted_candidates=attempts,
                    skipped=skipped,
                    warnings=["A matching PDF file is already attached in PURE. No change applied."],
                )

            put_response = await client.put(target_url, headers=headers, json=full_record, follow_redirects=True)
            put_response.raise_for_status()
            warnings.extend(pure_result.warnings)
            return PureAttachPdfResponse(
                doi=normalized_doi,
                pure_uuid=pure_uuid,
                attached=True,
                selection_policy=selection_policy,
                selected_pdf_url=chosen_candidate.url,
                uploaded_filename=filename,
                attempted_candidates=attempts,
                skipped=skipped,
                warnings=warnings,
            )

    def _validate_pure_config(self) -> None:
        if not self.settings.pure_base_url or not self.settings.pure_apikey:
            raise ValueError("PURE update requires PURE_BASE_URL and PURE_APIKEY in backend/.env.")

    async def _build_plan(
        self,
        request: PureEnrichmentDryRunRequest,
        normalized_doi: str,
        pure_result: SourceResult,
        client: httpx.AsyncClient,
    ) -> PureEnrichmentDryRunResponse:
        warnings = list(pure_result.warnings)
        skipped: list[PureSkippedEntity] = []
        payload = PureUpdatePlanPayload(doi=normalized_doi, publication=dict(request.publication))
        payload.identifiers = _sanitize_identifiers(request.identifiers)
        payload.full_text_candidates = _sanitize_full_text_candidates(request.full_text_candidates, skipped)

        if pure_result.status != "success":
            warnings.append("PURE was not available for enrichment dry-run.")
            return PureEnrichmentDryRunResponse(
                doi=normalized_doi,
                pure_status=pure_result.status,
                pure_record_found=False,
                warnings=warnings,
                skipped=skipped,
                payload=PureUpdatePlanPayload(doi=normalized_doi),
            )

        records = _extract_records(pure_result.raw or {})
        record = records[0] if records else {}
        pure_record_found = bool(record)
        if not pure_record_found:
            warnings.append("No PURE record available for this DOI; update may require explicit PURE UUID.")

        person_refs = _extract_person_references(record)
        org_refs = _extract_organization_references(record)

        for person in request.persons:
            if not person.identifiers:
                skipped.append(
                    PureSkippedEntity(
                        name=person.name,
                        entity_type="person",
                        reason="missing_identifier",
                        detail="Person requires at least one identifier for update eligibility.",
                        sources=person.sources,
                    )
                )
                continue
            match = await _find_person_match(person.name, person.identifiers, person_refs, client, self.settings)
            if not match:
                skipped.append(
                    PureSkippedEntity(
                        name=person.name,
                        entity_type="person",
                        reason="not_found_in_pure",
                        detail="Person not found as internal/external person in PURE. Skipped.",
                        sources=person.sources,
                    )
                )
                continue
            payload.persons.append(
                PureMatchedEntity(
                    name=person.name,
                    match_kind=match["kind"],
                    matched_on=match["matched_on"],
                    matched_value=match["matched_value"],
                    entity_uuid=match.get("entity_uuid"),
                    entity_system_name=match.get("entity_system_name"),
                    sources=person.sources,
                )
            )

        for organization in request.organizations:
            if not organization.identifiers:
                skipped.append(
                    PureSkippedEntity(
                        name=organization.name,
                        entity_type="organization",
                        reason="missing_identifier",
                        detail="Organization requires at least one identifier for update eligibility.",
                        sources=organization.sources,
                    )
                )
                continue
            match = await _find_organization_match(organization.name, organization.identifiers, org_refs, client, self.settings)
            if not match:
                skipped.append(
                    PureSkippedEntity(
                        name=organization.name,
                        entity_type="organization",
                        reason="not_found_in_pure",
                        detail="Organization not found as internal/external organization in PURE. Skipped.",
                        sources=organization.sources,
                    )
                )
                continue
            payload.organizations.append(
                PureMatchedEntity(
                    name=organization.name,
                    match_kind=match["kind"],
                    matched_on=match["matched_on"],
                    matched_value=match["matched_value"],
                    entity_uuid=match.get("entity_uuid"),
                    entity_system_name=match.get("entity_system_name"),
                    sources=organization.sources,
                )
            )

        return PureEnrichmentDryRunResponse(
            doi=normalized_doi,
            pure_status=pure_result.status,
            pure_record_found=pure_record_found,
            accepted_publication_fields=len(payload.publication),
            accepted_identifiers=len(payload.identifiers),
            accepted_full_text_candidates=len(payload.full_text_candidates),
            accepted_persons=len(payload.persons),
            accepted_organizations=len(payload.organizations),
            skipped=skipped,
            warnings=warnings,
            payload=payload,
        )


def _extract_records(payload: dict) -> list[dict]:
    for key in ("items", "results", "entries"):
        values = payload.get(key)
        if isinstance(values, list):
            return [item for item in values if isinstance(item, dict)]
    if payload and isinstance(payload, dict):
        return [payload]
    return []


def _extract_person_references(record: dict) -> list[dict[str, str]]:
    refs: list[dict[str, str]] = []
    for candidate in _iter_dicts(record.get("contributors")):
        refs.extend(_entity_reference_dicts(candidate, "contributor"))
        person = candidate.get("person")
        external = candidate.get("externalPerson")
        if isinstance(person, dict):
            refs.extend(_entity_reference_dicts(person, "internal_person"))
        if isinstance(external, dict):
            refs.extend(_entity_reference_dicts(external, "external_person"))
    return refs


def _extract_organization_references(record: dict) -> list[dict[str, str]]:
    refs: list[dict[str, str]] = []
    for candidate in _iter_dicts(record.get("organizations")):
        refs.extend(_entity_reference_dicts(candidate, "internal_organization"))
    for candidate in _iter_dicts(record.get("externalOrganizations")):
        refs.extend(_entity_reference_dicts(candidate, "external_organization"))
    return refs


async def _find_person_match(name: str, identifiers: Iterable, references: list[dict[str, str]], client: httpx.AsyncClient, settings: Settings) -> dict[str, str] | None:
    local = _find_match(name, identifiers, references)
    if local:
        if local["kind"] == "internal_person":
            local["entity_system_name"] = "Person"
        if local["kind"] == "external_person":
            local["entity_system_name"] = "ExternalPerson"
        return local
    return await _find_global_entity_match(name, identifiers, ("persons", "external-persons"), client, settings)


async def _find_organization_match(name: str, identifiers: Iterable, references: list[dict[str, str]], client: httpx.AsyncClient, settings: Settings) -> dict[str, str] | None:
    local = _find_match(name, identifiers, references)
    if local:
        if local["kind"] == "internal_organization":
            local["entity_system_name"] = "Organization"
        if local["kind"] == "external_organization":
            local["entity_system_name"] = "ExternalOrganization"
        return local
    return await _find_global_entity_match(name, identifiers, ("organizations", "external-organizations"), client, settings)


async def _find_global_entity_match(
    name: str,
    identifiers: Iterable,
    endpoints: tuple[str, str],
    client: httpx.AsyncClient,
    settings: Settings,
) -> dict[str, str] | None:
    base_url = settings.pure_base_url.rstrip("/")
    headers = {"api-key": settings.pure_apikey, "Accept": "application/json", "Content-Type": "application/json"}
    search_terms = [str(item.value).strip() for item in identifiers if str(item.value).strip()]
    search_terms.append(name)

    for endpoint in endpoints:
        search_url = f"{base_url}/{endpoint}/search"
        for term in search_terms:
            response = await client.post(search_url, headers=headers, json={"searchString": term, "size": 10, "offset": 0}, follow_redirects=True)
            if response.status_code >= 400:
                continue
            try:
                body = response.json()
            except ValueError:
                continue
            items = body.get("items")
            if not isinstance(items, list) or not items:
                continue
            first = items[0]
            uuid = _to_text(first.get("uuid"))
            if not uuid:
                continue
            is_external = endpoint.startswith("external-")
            if endpoint.endswith("persons"):
                return {
                    "kind": "external_person" if is_external else "internal_person",
                    "matched_on": "search",
                    "matched_value": term,
                    "entity_uuid": uuid,
                    "entity_system_name": "ExternalPerson" if is_external else "Person",
                }
            return {
                "kind": "external_organization" if is_external else "internal_organization",
                "matched_on": "search",
                "matched_value": term,
                "entity_uuid": uuid,
                "entity_system_name": "ExternalOrganization" if is_external else "Organization",
            }
    return None


def _find_match(name: str, identifiers: Iterable, references: list[dict[str, str]]) -> dict[str, str] | None:
    target_name = _normalize_text(name)
    target_signature = _name_signature(name)
    id_pairs = {
        (str(item.type).strip().lower(), _normalize_identifier_value(str(item.value).strip()))
        for item in identifiers
        if str(item.type).strip() and str(item.value).strip()
    }
    if not id_pairs:
        return None

    for reference in references:
        for ref_key, ref_value in reference.items():
            if ref_key.startswith("id:"):
                parts = ref_key.split(":", maxsplit=1)
                ref_type = parts[1] if len(parts) == 2 else ""
                if (ref_type, _normalize_identifier_value(ref_value)) in id_pairs:
                    return {
                        "kind": reference.get("kind", "reference"),
                        "matched_on": ref_type,
                        "matched_value": ref_value,
                        "entity_uuid": reference.get("id:uuid"),
                    }
        ref_name = reference.get("name", "")
        if target_name and ref_name and _names_compatible(target_name, target_signature, _normalize_text(ref_name), _name_signature(ref_name)):
            return {
                "kind": reference.get("kind", "reference"),
                "matched_on": "name",
                "matched_value": ref_name,
                "entity_uuid": reference.get("id:uuid"),
            }
    return None


def _entity_reference_dicts(entity: dict, kind: str) -> list[dict[str, str]]:
    refs: list[dict[str, str]] = []
    row: dict[str, str] = {"kind": kind}
    name = _person_name(entity)
    if name:
        row["name"] = name

    for key in ("uuid", "id"):
        value = _to_text(entity.get(key))
        if value:
            row[f"id:{key.lower()}"] = value.lower()

    for key in ("orcid", "orcidId", "orcid_id", "scopusAuthorId", "scopus_author_id", "researcherId", "researcher_id", "ror"):
        value = _to_text(entity.get(key))
        if value:
            id_type = "orcid" if "orcid" in key.lower() else "ror" if key.lower() == "ror" else key.lower()
            row[f"id:{id_type}"] = _normalize_identifier_value(value)

    for identifier in _iter_dicts(entity.get("identifiers")):
        id_type = (_to_text(identifier.get("type")) or _to_text(identifier.get("idType")) or _to_text(identifier.get("idSource")) or "").lower()
        id_value = _to_text(identifier.get("value")) or _to_text(identifier.get("id"))
        if id_type and id_value:
            row[f"id:{id_type}"] = _normalize_identifier_value(id_value)

    if len(row) > 1:
        refs.append(row)
    return refs


def _apply_publication_updates(record: dict, publication: dict[str, str], changed_fields: list[str], warnings: list[str]) -> dict:
    mapped = {
        "title": _set_title,
        "journal": _set_journal,
        "abstract": _set_abstract,
        "volume": _set_volume,
        "issue": _set_issue,
        "pages": _set_pages,
        "open_access_status": _set_open_access_status,
        "license": _set_license,
        "keywords": _set_keywords,
        "subjects": _set_subjects,
        "language": _set_language,
        "published_year": _set_published_year,
        "published_date": _set_published_date,
    }
    for field, value in publication.items():
        setter = mapped.get(field)
        if not setter:
            warnings.append(f"Field '{field}' is not mapped for PURE update and was skipped.")
            continue
        if setter(record, value):
            changed_fields.append(field)
    return record


def _apply_contributor_updates(record: dict, persons: list[PureMatchedEntity]) -> int:
    contributors = record.setdefault("contributors", [])
    if not isinstance(contributors, list):
        return 0
    existing_person_ids = {
        _to_text(item.get("person", {}).get("uuid"))
        for item in contributors
        if isinstance(item, dict) and isinstance(item.get("person"), dict)
    }
    existing_external_ids = {
        _to_text(item.get("externalPerson", {}).get("uuid"))
        for item in contributors
        if isinstance(item, dict) and isinstance(item.get("externalPerson"), dict)
    }
    role_template = _first_contributor_role(contributors)
    added = 0
    for person in persons:
        if not person.entity_uuid:
            continue
        if person.entity_system_name == "Person" and person.entity_uuid in existing_person_ids:
            continue
        if person.entity_system_name == "ExternalPerson" and person.entity_uuid in existing_external_ids:
            continue
        contributor = {
            "typeDiscriminator": "InternalContributorAssociation" if person.entity_system_name == "Person" else "ExternalContributorAssociation",
            "name": _split_name(person.name),
            "role": role_template,
            "correspondingAuthor": False,
            "associationHidden": False,
            "hidden": False,
            "externalOrganizations": [],
        }
        if person.entity_system_name == "Person":
            contributor["person"] = {"systemName": "Person", "uuid": person.entity_uuid}
            existing_person_ids.add(person.entity_uuid)
        else:
            contributor["externalPerson"] = {"systemName": "ExternalPerson", "uuid": person.entity_uuid}
            existing_external_ids.add(person.entity_uuid)
        contributors.append(contributor)
        added += 1
    return added


def _apply_organization_updates(record: dict, organizations: list[PureMatchedEntity]) -> int:
    internal_orgs = record.setdefault("organizations", [])
    external_orgs = record.setdefault("externalOrganizations", [])
    if not isinstance(internal_orgs, list):
        internal_orgs = []
        record["organizations"] = internal_orgs
    if not isinstance(external_orgs, list):
        external_orgs = []
        record["externalOrganizations"] = external_orgs

    internal_ids = {_to_text(item.get("uuid")) for item in internal_orgs if isinstance(item, dict)}
    external_ids = {_to_text(item.get("uuid")) for item in external_orgs if isinstance(item, dict)}
    added = 0
    for org in organizations:
        if not org.entity_uuid:
            continue
        if org.entity_system_name == "Organization":
            if org.entity_uuid in internal_ids:
                continue
            internal_orgs.append({"systemName": "Organization", "uuid": org.entity_uuid})
            internal_ids.add(org.entity_uuid)
            added += 1
        elif org.entity_system_name == "ExternalOrganization":
            if org.entity_uuid in external_ids:
                continue
            external_orgs.append({"systemName": "ExternalOrganization", "uuid": org.entity_uuid})
            external_ids.add(org.entity_uuid)
            added += 1
    return added


def _apply_identifier_updates(record: dict, identifiers: list[PureSelectedIdentifier]) -> int:
    if not identifiers:
        return 0
    bucket = record.setdefault("identifiers", [])
    if not isinstance(bucket, list):
        bucket = []
        record["identifiers"] = bucket

    existing_keys = {_identifier_key(item) for item in bucket if isinstance(item, dict)}
    added = 0
    for identifier in identifiers:
        key = (identifier.type.strip().lower(), _normalize_identifier_value(identifier.value))
        if key in existing_keys:
            continue
        bucket.append(_identifier_payload(identifier.type, identifier.value))
        existing_keys.add(key)
        added += 1
    return added


def _apply_full_text_candidate_updates(record: dict, candidates: list[PureSelectedFullTextCandidate]) -> int:
    if not candidates:
        return 0
    versions = record.setdefault("electronicVersions", [])
    if not isinstance(versions, list):
        versions = []
        record["electronicVersions"] = versions

    existing_urls = {
        _normalize_url(_to_text(item.get("link")) or _to_text(item.get("url")))
        for item in versions
        if isinstance(item, dict)
    }
    existing_urls.discard("")
    existing_dois = {
        _extract_doi(_to_text(item.get("doi")) or "") or ""
        for item in versions
        if isinstance(item, dict)
    }
    existing_dois.discard("")

    added = 0
    for candidate in candidates:
        normalized_url = _normalize_url(candidate.url)
        candidate_doi = _extract_doi(candidate.url) or ""
        if not normalized_url or normalized_url in existing_urls or (candidate_doi and candidate_doi in existing_dois):
            continue
        electronic_version = _build_electronic_version(candidate)
        if not electronic_version:
            continue
        versions.append(electronic_version)
        existing_urls.add(normalized_url)
        if candidate_doi:
            existing_dois.add(candidate_doi)
        added += 1
    return added


def _set_title(record: dict, value: str) -> bool:
    current = _to_text(record.get("title", {}).get("value")) if isinstance(record.get("title"), dict) else _to_text(record.get("title"))
    if current == value:
        return False
    record["title"] = {"value": value}
    return True


def _set_publisher(record: dict, value: str) -> bool:
    current = _to_text(record.get("publisher"))
    if current == value:
        return False
    record["publisher"] = value
    return True


def _set_journal(record: dict, value: str) -> bool:
    journal_association = record.setdefault("journalAssociation", {})
    if not isinstance(journal_association, dict):
        journal_association = {}
        record["journalAssociation"] = journal_association
    title_obj = journal_association.setdefault("title", {})
    if not isinstance(title_obj, dict):
        title_obj = {}
        journal_association["title"] = title_obj
    current = _to_text(title_obj.get("title"))
    if current == value:
        return False
    title_obj["title"] = value
    return True


def _set_abstract(record: dict, value: str) -> bool:
    current_obj = record.get("abstract")
    current = _to_text(current_obj)
    if current == value:
        return False
    # PURE expects a localized payload object for abstract text.
    record["abstract"] = {"en_GB": value}
    return True


def _set_volume(record: dict, value: str) -> bool:
    current = _to_text(record.get("volume"))
    if current == value:
        return False
    record["volume"] = value
    return True


def _set_issue(record: dict, value: str) -> bool:
    current = _to_text(record.get("journalNumber"))
    if current == value:
        return False
    record["journalNumber"] = value
    return True


def _set_pages(record: dict, value: str) -> bool:
    current = _to_text(record.get("pages"))
    if current == value:
        return False
    record["pages"] = value
    return True


def _set_published_year(record: dict, value: str) -> bool:
    year = _parse_year(value)
    if year is None:
        return False
    statuses = record.setdefault("publicationStatuses", [])
    if not isinstance(statuses, list) or not statuses:
        statuses = [{"current": True, "publicationDate": {"year": year}}]
        record["publicationStatuses"] = statuses
        return True
    first = statuses[0]
    if not isinstance(first, dict):
        return False
    pub_date = first.setdefault("publicationDate", {})
    current = pub_date.get("year")
    if current == year:
        return False
    pub_date["year"] = year
    return True


def _set_published_date(record: dict, value: str) -> bool:
    try:
        parts = [int(part) for part in value.split("-")]
        if len(parts) == 1:
            parsed = date(parts[0], 1, 1)
        elif len(parts) == 2:
            parsed = date(parts[0], parts[1], 1)
        else:
            parsed = date(parts[0], parts[1], parts[2])
    except Exception:
        return False
    statuses = record.setdefault("publicationStatuses", [])
    if not isinstance(statuses, list) or not statuses:
        statuses = [{"current": True, "publicationDate": {"year": parsed.year, "month": parsed.month, "day": parsed.day}}]
        record["publicationStatuses"] = statuses
        return True
    first = statuses[0]
    if not isinstance(first, dict):
        return False
    pub_date = first.setdefault("publicationDate", {})
    previous = (pub_date.get("year"), pub_date.get("month"), pub_date.get("day"))
    next_value = (parsed.year, parsed.month, parsed.day)
    if previous == next_value:
        return False
    pub_date["year"] = parsed.year
    pub_date["month"] = parsed.month
    pub_date["day"] = parsed.day
    return True


def _set_open_access_status(record: dict, value: str) -> bool:
    electronic = _ensure_first_electronic_version(record)
    normalized = value.strip().lower()
    access_map = {
        "open": ("/dk/atira/pure/core/openaccesspermission/open", "Open"),
        "gold": ("/dk/atira/pure/core/openaccesspermission/open", "Open"),
        "green": ("/dk/atira/pure/core/openaccesspermission/open", "Open"),
        "likely_open": ("/dk/atira/pure/core/openaccesspermission/open", "Open"),
        "closed": ("/dk/atira/pure/core/openaccesspermission/closed", "Closed"),
        "restricted": ("/dk/atira/pure/core/openaccesspermission/restricted", "Restricted"),
        "unknown": ("/dk/atira/pure/core/openaccesspermission/unknown", "Unknown / No information"),
    }
    uri, term = access_map.get(normalized, ("/dk/atira/pure/core/openaccesspermission/unknown", value.strip()))
    current_uri = _to_text((electronic.get("accessType") or {}).get("uri")) if isinstance(electronic.get("accessType"), dict) else None
    current_term = _to_text(((electronic.get("accessType") or {}).get("term") or {}).get("en_GB")) if isinstance((electronic.get("accessType") or {}).get("term"), dict) else None
    if current_uri == uri and current_term == term:
        return False
    electronic["accessType"] = {"uri": uri, "term": {"en_GB": term}}
    return True


def _set_license(record: dict, value: str) -> bool:
    electronic = _ensure_first_electronic_version(record)
    normalized = value.strip().lower().replace("-", " ").replace("_", " ")
    license_map = {
        "cc by": ("/dk/atira/pure/core/document/licenses/cc_by", "CC BY"),
        "cc by 4.0": ("/dk/atira/pure/core/document/licenses/cc_by", "CC BY"),
        "cc by sa": ("/dk/atira/pure/core/document/licenses/cc_by_sa", "CC BY-SA"),
        "cc by nc": ("/dk/atira/pure/core/document/licenses/cc_by_nc", "CC BY-NC"),
        "cc by nc sa": ("/dk/atira/pure/core/document/licenses/cc_by_nc_sa", "CC BY-NC-SA"),
        "cc by nd": ("/dk/atira/pure/core/document/licenses/cc_by_nd", "CC BY-ND"),
        "cc by nc nd": ("/dk/atira/pure/core/document/licenses/cc_by_nc_nd", "CC BY-NC-ND"),
    }
    uri, term = license_map.get(normalized, (None, value.strip()))
    current_uri = _to_text((electronic.get("licenseType") or {}).get("uri")) if isinstance(electronic.get("licenseType"), dict) else None
    current_term = _to_text(((electronic.get("licenseType") or {}).get("term") or {}).get("en_GB")) if isinstance((electronic.get("licenseType") or {}).get("term"), dict) else None
    if current_uri == uri and current_term == term:
        return False
    if uri:
        electronic["licenseType"] = {"uri": uri, "term": {"en_GB": term}}
    else:
        electronic["licenseType"] = {"term": {"en_GB": term}}
    return True


def _set_keywords(record: dict, value: str) -> bool:
    return _set_keyword_group(record, value)


def _set_subjects(record: dict, value: str) -> bool:
    return _set_keyword_group(record, value)


def _set_keyword_group(record: dict, value: str) -> bool:
    keywords = _parse_keyword_values(value)
    if not keywords:
        return False
    groups = record.setdefault("keywordGroups", [])
    if not isinstance(groups, list):
        groups = []
        record["keywordGroups"] = groups
    group = None
    for item in groups:
        if not isinstance(item, dict):
            continue
        if _to_text(item.get("logicalName")) == "keywordContainers":
            group = item
            break
    if group is None:
        group = {
            "typeDiscriminator": "FreeKeywordsKeywordGroup",
            "logicalName": "keywordContainers",
            "name": {"en_GB": "Keywords"},
            "keywords": [{"locale": "en_GB", "freeKeywords": keywords}],
        }
        groups.append(group)
        return True

    bucket_list = group.setdefault("keywords", [])
    if not isinstance(bucket_list, list):
        bucket_list = []
        group["keywords"] = bucket_list
    bucket = None
    for item in bucket_list:
        if isinstance(item, dict) and _to_text(item.get("locale")) in {"en_GB", "en"}:
            bucket = item
            break
    if bucket is None:
        bucket = {"locale": "en_GB", "freeKeywords": []}
        bucket_list.append(bucket)
    current = bucket.get("freeKeywords")
    existing = [item.strip() for item in current if isinstance(item, str) and item.strip()] if isinstance(current, list) else []
    merged = sorted(set(existing + keywords))
    if merged == existing:
        return False
    bucket["freeKeywords"] = merged
    return True


def _set_language(record: dict, value: str) -> bool:
    normalized = value.strip().lower()
    lang_map = {
        "en": ("/dk/atira/pure/core/languages/en_GB", "English"),
        "en-gb": ("/dk/atira/pure/core/languages/en_GB", "English"),
        "english": ("/dk/atira/pure/core/languages/en_GB", "English"),
        "nl": ("/dk/atira/pure/core/languages/nl_NL", "Dutch"),
        "nl-nl": ("/dk/atira/pure/core/languages/nl_NL", "Dutch"),
        "dutch": ("/dk/atira/pure/core/languages/nl_NL", "Dutch"),
    }
    uri, term = lang_map.get(normalized, ("", value.strip()))
    if not uri:
        # Avoid writing potentially invalid classification URIs for unknown languages.
        return False
    current_uri = _to_text((record.get("language") or {}).get("uri")) if isinstance(record.get("language"), dict) else None
    current_term = _to_text(((record.get("language") or {}).get("term") or {}).get("en_GB")) if isinstance((record.get("language") or {}).get("term"), dict) else None
    if current_uri == uri and current_term == term:
        return False
    record["language"] = {"uri": uri, "term": {"en_GB": term}}
    return True


def _ensure_first_electronic_version(record: dict) -> dict:
    versions = record.setdefault("electronicVersions", [])
    if not isinstance(versions, list):
        versions = []
        record["electronicVersions"] = versions
    if not versions or not isinstance(versions[0], dict):
        versions.insert(0, {"typeDiscriminator": "DoiElectronicVersion"})
    first = versions[0]
    if "typeDiscriminator" not in first:
        first["typeDiscriminator"] = "DoiElectronicVersion"
    return first


def _first_contributor_role(contributors: list[dict]) -> dict:
    for contributor in contributors:
        if not isinstance(contributor, dict):
            continue
        role = contributor.get("role")
        if isinstance(role, dict) and role.get("uri"):
            return role
    return {
        "uri": "/dk/atira/pure/researchoutput/roles/contributiontojournal/author",
        "term": {"en_GB": "Author"},
    }


def _split_name(full_name: str) -> dict[str, str]:
    tokens = [part for part in full_name.strip().split() if part]
    if not tokens:
        return {"firstName": "", "lastName": ""}
    if len(tokens) == 1:
        return {"firstName": tokens[0], "lastName": tokens[0]}
    return {"firstName": " ".join(tokens[:-1]), "lastName": tokens[-1]}


def _parse_year(value: str) -> int | None:
    stripped = value.strip()
    if len(stripped) == 4 and stripped.isdigit():
        return int(stripped)
    return None


def _parse_keyword_values(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def _sanitize_identifiers(identifiers: list[PureSelectedIdentifier]) -> list[PureSelectedIdentifier]:
    seen: set[tuple[str, str]] = set()
    out: list[PureSelectedIdentifier] = []
    for item in identifiers:
        id_type = item.type.strip().lower()
        id_value = _normalize_identifier_value(item.value)
        if not id_type or not id_value:
            continue
        key = (id_type, id_value)
        if key in seen:
            continue
        seen.add(key)
        out.append(
            PureSelectedIdentifier(
                type=id_type,
                value=id_value,
                url=item.url,
                sources=list(item.sources),
            )
        )
    return out


def _sanitize_full_text_candidates(
    candidates: list[PureSelectedFullTextCandidate],
    skipped: list[PureSkippedEntity],
) -> list[PureSelectedFullTextCandidate]:
    out: list[PureSelectedFullTextCandidate] = []
    seen: set[str] = set()
    for item in candidates:
        normalized_url = _normalize_url(item.url)
        if not normalized_url:
            continue
        if normalized_url in seen:
            continue
        seen.add(normalized_url)

        access = (item.access_status or "unknown").strip().lower()
        if access not in {"open", "likely_open"}:
            skipped.append(
                PureSkippedEntity(
                    name=item.label or item.url,
                    entity_type="full_text",
                    reason="unsafe_access_status",
                    detail=f"Full-text candidate skipped (access_status={access}). Only open/likely_open are auto-updated.",
                    sources=item.sources or ([item.source] if item.source else []),
                )
            )
            continue
        if not _extract_doi(normalized_url):
            skipped.append(
                PureSkippedEntity(
                    name=item.label or item.url,
                    entity_type="full_text",
                    reason="unsupported_link_format",
                    detail="PURE auto-update currently supports DOI-based electronic versions only; non-DOI PDF/URL links are kept as candidates.",
                    sources=item.sources or ([item.source] if item.source else []),
                )
            )
            continue
        out.append(
            PureSelectedFullTextCandidate(
                url=normalized_url,
                source=item.source,
                label=item.label,
                link_type=item.link_type,
                format=item.format,
                access_status=access,
                license=item.license,
                sources=list(item.sources),
            )
        )
    return out


def _normalize_identifier_value(value: str) -> str:
    normalized = value.strip().lower()
    if not normalized:
        return normalized
    if normalized.startswith("https://orcid.org/"):
        return normalized.replace("https://orcid.org/", "", 1)
    if normalized.startswith("http://orcid.org/"):
        return normalized.replace("http://orcid.org/", "", 1)
    if normalized.startswith("https://ror.org/"):
        return normalized.replace("https://ror.org/", "", 1)
    if normalized.startswith("http://ror.org/"):
        return normalized.replace("http://ror.org/", "", 1)
    return normalized


def _normalize_url(value: str | None) -> str:
    if not value:
        return ""
    return value.strip()


def _identifier_key(item: dict) -> tuple[str, str]:
    item_type = item.get("type")
    type_term = _to_text(item_type.get("term")) if isinstance(item_type, dict) else None
    type_uri = _to_text(item_type.get("uri")) if isinstance(item_type, dict) else None
    id_type = _to_text(item.get("idSource")) or type_term or type_uri or "unknown"
    value = _to_text(item.get("value")) or _to_text(item.get("id")) or ""
    return (id_type.strip().lower(), _normalize_identifier_value(value))


def _identifier_payload(id_type: str, value: str) -> dict:
    return {
        "typeDiscriminator": "Id",
        "idSource": id_type.upper(),
        "value": value,
    }


def _build_electronic_version(candidate: PureSelectedFullTextCandidate) -> dict | None:
    doi_value = _extract_doi(candidate.url)
    if not doi_value:
        return None
    access_uri, access_term = _map_access_type(candidate.access_status or "unknown")
    payload: dict = {
        "typeDiscriminator": "DoiElectronicVersion",
        "doi": doi_value,
        "accessType": {"uri": access_uri, "term": {"en_GB": access_term}},
        "versionType": {
            "uri": "/dk/atira/pure/researchoutput/electronicversion/versiontype/publishersversion",
            "term": {"en_GB": "Final published version"},
        },
    }
    if candidate.license:
        payload["licenseType"] = {"term": {"en_GB": candidate.license}}
    if candidate.source:
        payload["description"] = f"Discovered by DOI Resolver ({candidate.source})"
    return payload


def _map_access_type(value: str) -> tuple[str, str]:
    normalized = value.strip().lower()
    if normalized in {"open", "gold", "green"}:
        return ("/dk/atira/pure/core/openaccesspermission/open", "Open")
    if normalized == "likely_open":
        return ("/dk/atira/pure/core/openaccesspermission/open", "Likely open")
    if normalized in {"restricted", "closed"}:
        return ("/dk/atira/pure/core/openaccesspermission/restricted", "Restricted")
    return ("/dk/atira/pure/core/openaccesspermission/unknown", "Unknown / No information")


def _map_license_type(value: str) -> tuple[str | None, str]:
    normalized = value.strip().lower().replace("-", " ").replace("_", " ")
    mapping = {
        "cc by": ("/dk/atira/pure/core/document/licenses/cc_by", "CC BY"),
        "cc by 4.0": ("/dk/atira/pure/core/document/licenses/cc_by", "CC BY"),
        "cc by sa": ("/dk/atira/pure/core/document/licenses/cc_by_sa", "CC BY-SA"),
        "cc by nc": ("/dk/atira/pure/core/document/licenses/cc_by_nc", "CC BY-NC"),
        "cc by nc sa": ("/dk/atira/pure/core/document/licenses/cc_by_nc_sa", "CC BY-NC-SA"),
        "cc by nd": ("/dk/atira/pure/core/document/licenses/cc_by_nd", "CC BY-ND"),
        "cc by nc nd": ("/dk/atira/pure/core/document/licenses/cc_by_nc_nd", "CC BY-NC-ND"),
    }
    return mapping.get(normalized, (None, value.strip()))


def _extract_doi(value: str) -> str | None:
    text = value.strip()
    if not text:
        return None
    match = re.search(r"10\.\d{4,9}/\S+", text, re.IGNORECASE)
    if not match:
        return None
    doi = match.group(0).rstrip(").,;")
    return doi.lower()


def _pick_attachable_pdf_candidates(
    candidates: list[PureSelectedFullTextCandidate],
    skipped: list[PureSkippedEntity],
    *,
    include_weak: bool = False,
) -> list[PureSelectedFullTextCandidate]:
    eligible: list[tuple[int, int, PureSelectedFullTextCandidate]] = []
    for item in candidates:
        access = (item.access_status or "unknown").strip().lower()
        if access not in {"open", "likely_open"}:
            continue
        url = (item.url or "").strip()
        if not url:
            continue
        quality, score = _score_pdf_candidate(item)
        if quality != "direct" and not include_weak:
            skipped.append(
                PureSkippedEntity(
                    name=item.label or item.url,
                    entity_type="full_text",
                    reason="risky_pdf_candidate",
                    detail="Candidate is not a high-confidence direct PDF link. Enable inclusive policy to try risky links.",
                    sources=item.sources or ([item.source] if item.source else []),
                )
            )
            continue
        access_rank = 0 if access == "open" else 1
        eligible.append((access_rank, -score, item))
    eligible.sort(key=lambda row: (row[0], row[1]))
    return [row[2] for row in eligible]


def _score_pdf_candidate(candidate: PureSelectedFullTextCandidate) -> tuple[str, int]:
    score = 0
    link_type = (candidate.link_type or "").lower()
    fmt = (candidate.format or "").lower()
    url = (candidate.url or "").strip().lower()

    if "pdf" in fmt:
        score += 4
    if "pdf" in link_type:
        score += 4
    if url.endswith(".pdf"):
        score += 5
    if any(token in url for token in ("/pdf", "download=pdf", "format=pdf", "fulltext.pdf")):
        score += 2
    if any(token in link_type for token in ("landing", "page", "repository")):
        score -= 2
    if any(token in url for token in ("landing", "/article/", "/abs/", "/doi/")) and not url.endswith(".pdf"):
        score -= 2

    if score >= 5:
        return ("direct", score)
    if score >= 2:
        return ("likely", score)
    return ("weak", score)


class _PdfPreflightResult:
    def __init__(
        self,
        ok: bool,
        detail: str,
        *,
        http_status: int | None = None,
        content_type: str | None = None,
    ) -> None:
        self.ok = ok
        self.detail = detail
        self.http_status = http_status
        self.content_type = content_type


async def _preflight_pdf_candidate(client: httpx.AsyncClient, url: str) -> _PdfPreflightResult:
    try:
        response = await client.head(url, follow_redirects=True)
    except httpx.HTTPError:
        return _PdfPreflightResult(ok=True, detail="HEAD check unavailable; trying direct download.")

    content_type = (response.headers.get("content-type") or "").lower()
    if response.status_code >= 400:
        if response.status_code in {401, 403}:
            return _PdfPreflightResult(
                ok=False,
                detail=f"HTTP {response.status_code} indicates protected access.",
                http_status=response.status_code,
                content_type=content_type or None,
            )
        if response.status_code == 404:
            return _PdfPreflightResult(
                ok=False,
                detail="HTTP 404: source URL not found.",
                http_status=response.status_code,
                content_type=content_type or None,
            )
        return _PdfPreflightResult(
            ok=False,
            detail=f"HTTP {response.status_code}: source did not provide an accessible file.",
            http_status=response.status_code,
            content_type=content_type or None,
        )
    if "application/pdf" in content_type:
        return _PdfPreflightResult(ok=True, detail="Direct PDF content-type detected.", content_type=content_type)
    if "text/html" in content_type:
        return _PdfPreflightResult(
            ok=False,
            detail="URL resolves to HTML landing/challenge page, not a PDF file.",
            content_type=content_type,
        )
    return _PdfPreflightResult(ok=True, detail="Preflight passed with unknown content-type.", content_type=content_type or None)


async def _download_pdf_bytes(client: httpx.AsyncClient, url: str, max_bytes: int) -> tuple[bytes, str]:
    response = await client.get(url, follow_redirects=True)
    if response.status_code >= 400:
        content_type = (response.headers.get("content-type") or "").lower()
        if "text/html" in content_type:
            raise ValueError(
                f"HTTP {response.status_code} returned HTML instead of PDF (likely access protection/challenge)."
            )
        raise ValueError(f"HTTP {response.status_code} while fetching candidate.")
    payload = response.content
    if len(payload) > max_bytes:
        raise ValueError(f"PDF candidate exceeds size limit ({len(payload)} bytes > {max_bytes} bytes).")
    content_type = (response.headers.get("content-type") or "").lower()
    is_pdf = "application/pdf" in content_type or payload.startswith(b"%PDF-")
    if not is_pdf:
        raise ValueError(f"Selected candidate returned non-PDF content (content-type={content_type or 'unknown'}).")
    return payload, _infer_pdf_filename(url, response.headers.get("content-disposition"))


async def _upload_pdf_to_pure(
    client: httpx.AsyncClient,
    base_url: str,
    apikey: str,
    filename: str,
    content: bytes,
) -> dict:
    upload_url = f"{base_url}/research-outputs/file-uploads"
    headers = {
        "api-key": apikey,
        "Accept": "application/json",
        "Content-Type": "application/pdf",
    }
    response: httpx.Response | None = None
    for attempt in range(1, 4):
        response = await client.put(
            upload_url,
            headers=headers,
            content=content,
            follow_redirects=True,
        )
        if response.status_code in {408, 429} or response.status_code >= 500:
            if attempt < 3:
                await asyncio.sleep(0.4 * attempt)
                continue
        break
    if response is None:
        raise ValueError("PURE file upload failed before receiving a response.")
    response.raise_for_status()
    try:
        body = response.json()
    except ValueError as exc:
        raise ValueError("PURE file upload did not return JSON.") from exc
    file_ref = _extract_uploaded_file_reference(body)
    if not file_ref:
        raise ValueError("PURE file upload response did not include a usable file reference.")
    return file_ref


def _extract_uploaded_file_reference(body: object) -> dict | None:
    if not isinstance(body, dict):
        return None
    upload_key = _to_text(body.get("key"))
    if upload_key:
        return {
            "uploadedFile": {
                "key": upload_key,
            }
        }
    nested = body.get("uploadedFile")
    if isinstance(nested, dict) and _to_text(nested.get("key")):
        return {"uploadedFile": {"key": _to_text(nested.get("key"))}}
    return None


def _apply_file_electronic_version_update(
    record: dict,
    file_ref: dict,
    candidate: PureSelectedFullTextCandidate,
    filename: str,
) -> int:
    versions = record.setdefault("electronicVersions", [])
    if not isinstance(versions, list):
        versions = []
        record["electronicVersions"] = versions

    uploaded_file = file_ref.get("uploadedFile") if isinstance(file_ref, dict) else None
    target_upload_key = _to_text(uploaded_file.get("key")) if isinstance(uploaded_file, dict) else None
    for existing in versions:
        if not isinstance(existing, dict):
            continue
        file_obj = existing.get("file")
        if not isinstance(file_obj, dict):
            continue
        existing_uploaded = file_obj.get("uploadedFile")
        existing_key = _to_text(existing_uploaded.get("key")) if isinstance(existing_uploaded, dict) else None
        if target_upload_key and existing_key == target_upload_key:
            return 0

    access_uri, access_term = _map_access_type(candidate.access_status or "open")
    entry: dict = {
        "typeDiscriminator": "FileElectronicVersion",
        "title": filename.rsplit(".", maxsplit=1)[0],
        "rightsStatement": "",
        "accessType": {"uri": access_uri, "term": {"en_GB": access_term}},
        "versionType": {
            "uri": "/dk/atira/pure/researchoutput/electronicversion/versiontype/publishersversion",
            "term": {"en_GB": "Final published version"},
        },
        "file": {
            "fileName": filename,
            "mimeType": "application/pdf",
            "uploadedFile": uploaded_file if isinstance(uploaded_file, dict) else None,
        },
    }
    if not entry["file"]["uploadedFile"]:
        return 0
    if candidate.license:
        license_uri, license_term = _map_license_type(candidate.license)
        if license_uri:
            entry["licenseType"] = {"uri": license_uri, "term": {"en_GB": license_term}}
        else:
            entry["userDefinedLicense"] = candidate.license
    versions.append(entry)
    return 1


def _infer_pdf_filename(url: str, content_disposition: str | None) -> str:
    if content_disposition:
        match = re.search(r'filename\*?=(?:UTF-8\'\')?"?([^\";]+)"?', content_disposition, re.IGNORECASE)
        if match:
            candidate = unquote(match.group(1)).strip()
            if candidate.lower().endswith(".pdf"):
                return candidate
            if candidate:
                return f"{candidate}.pdf"
    parsed = urlparse(url)
    tail = parsed.path.rsplit("/", maxsplit=1)[-1]
    tail = unquote(tail).strip()
    if tail.lower().endswith(".pdf") and tail:
        return tail
    doi_from_url = _extract_doi(url)
    if doi_from_url:
        safe = doi_from_url.replace("/", "_")
        return f"{safe}.pdf"
    return "fulltext.pdf"


def _person_name(entity: dict) -> str | None:
    name = _to_text(entity.get("name")) or _to_text(entity.get("displayName")) or _to_text(entity.get("fullName"))
    if name:
        return name
    first = _to_text(entity.get("firstName"))
    last = _to_text(entity.get("lastName")) or _to_text(entity.get("familyName"))
    full = " ".join(part for part in (first, last) if part)
    return full or None


def _iter_dicts(value: object) -> list[dict]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, dict)]


def _to_text(value: object) -> str | None:
    if isinstance(value, str) and value.strip():
        return value.strip()
    if isinstance(value, dict):
        for key in ("value", "text", "title", "name", "en_GB", "en_US", "en"):
            nested = value.get(key)
            if isinstance(nested, str) and nested.strip():
                return nested.strip()
        first = value.get("firstName")
        last = value.get("lastName")
        if isinstance(first, str) or isinstance(last, str):
            full = " ".join(part.strip() for part in (first, last) if isinstance(part, str) and part.strip())
            if full:
                return full
    return None


def _normalize_text(value: str) -> str:
    return " ".join(value.strip().lower().split())


def _name_signature(value: str) -> str:
    cleaned = _normalize_text(value).replace(".", " ").replace("’", "'")
    tokens = [token for token in re.split(r"\s+", cleaned) if token]
    if len(tokens) < 2:
        return cleaned
    first = tokens[0]
    last = tokens[-1]
    if not first or not last:
        return cleaned
    return f"{first[0]} {last}"


def _names_compatible(target_name: str, target_signature: str, ref_name: str, ref_signature: str) -> bool:
    if target_name == ref_name:
        return True
    if target_signature and ref_signature and target_signature == ref_signature:
        return True
    return False
