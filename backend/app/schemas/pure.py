from __future__ import annotations

from pydantic import BaseModel, Field


class PureSelectedIdentifier(BaseModel):
    type: str
    value: str
    url: str | None = None
    sources: list[str] = Field(default_factory=list)


class PureSelectedFullTextCandidate(BaseModel):
    url: str
    source: str | None = None
    label: str | None = None
    link_type: str | None = None
    format: str | None = None
    access_status: str | None = None
    license: str | None = None
    sources: list[str] = Field(default_factory=list)


class PureSelectedPerson(BaseModel):
    name: str
    identifiers: list[PureSelectedIdentifier] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)


class PureSelectedOrganization(BaseModel):
    name: str
    identifiers: list[PureSelectedIdentifier] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)


class PureEnrichmentDryRunRequest(BaseModel):
    doi: str = Field(min_length=1, max_length=512)
    publication: dict[str, str] = Field(default_factory=dict)
    identifiers: list[PureSelectedIdentifier] = Field(default_factory=list)
    full_text_candidates: list[PureSelectedFullTextCandidate] = Field(default_factory=list)
    persons: list[PureSelectedPerson] = Field(default_factory=list)
    organizations: list[PureSelectedOrganization] = Field(default_factory=list)


class PureMatchedEntity(BaseModel):
    name: str
    match_kind: str
    matched_on: str
    matched_value: str
    entity_uuid: str | None = None
    entity_system_name: str | None = None
    accepted: bool = True
    sources: list[str] = Field(default_factory=list)


class PureSkippedEntity(BaseModel):
    name: str
    entity_type: str
    reason: str
    detail: str
    sources: list[str] = Field(default_factory=list)


class PureUpdatePlanPayload(BaseModel):
    doi: str
    publication: dict[str, str] = Field(default_factory=dict)
    identifiers: list[PureSelectedIdentifier] = Field(default_factory=list)
    full_text_candidates: list[PureSelectedFullTextCandidate] = Field(default_factory=list)
    persons: list[PureMatchedEntity] = Field(default_factory=list)
    organizations: list[PureMatchedEntity] = Field(default_factory=list)


class PureEnrichmentDryRunResponse(BaseModel):
    doi: str
    pure_status: str
    pure_record_found: bool
    accepted_publication_fields: int = 0
    accepted_identifiers: int = 0
    accepted_full_text_candidates: int = 0
    accepted_persons: int = 0
    accepted_organizations: int = 0
    skipped: list[PureSkippedEntity] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    payload: PureUpdatePlanPayload


class PureEnrichmentUpdateRequest(PureEnrichmentDryRunRequest):
    pure_uuid: str | None = None


class PureEnrichmentUpdateResponse(BaseModel):
    doi: str
    pure_uuid: str | None = None
    updated: bool = False
    changed_fields: list[str] = Field(default_factory=list)
    added_identifiers: int = 0
    added_full_text_candidates: int = 0
    added_persons: int = 0
    added_organizations: int = 0
    skipped: list[PureSkippedEntity] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class PureAttachPdfRequest(BaseModel):
    doi: str = Field(min_length=1, max_length=512)
    pure_uuid: str | None = None
    full_text_candidates: list[PureSelectedFullTextCandidate] = Field(default_factory=list)
    include_weak_pdf_candidates: bool = False


class PurePdfAttempt(BaseModel):
    url: str
    quality: str | None = None
    outcome: str
    detail: str | None = None
    http_status: int | None = None
    content_type: str | None = None


class PureAttachPdfResponse(BaseModel):
    doi: str
    pure_uuid: str | None = None
    attached: bool = False
    selection_policy: str = "safe"
    selected_pdf_url: str | None = None
    uploaded_filename: str | None = None
    attempted_candidates: list[PurePdfAttempt] = Field(default_factory=list)
    skipped: list[PureSkippedEntity] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
