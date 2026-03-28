from __future__ import annotations

from pydantic import BaseModel, Field


class ProvenanceEntry(BaseModel):
    source: str
    field: str
    value: str | None = None
    note: str | None = None


class Identifier(BaseModel):
    type: str
    value: str
    url: str | None = None
    provenance: list[ProvenanceEntry] = Field(default_factory=list)


class RelatedIdentifier(BaseModel):
    relation_type: str
    identifier_type: str
    value: str
    url: str | None = None
    provenance: list[ProvenanceEntry] = Field(default_factory=list)


class Organization(BaseModel):
    name: str
    country: str | None = None
    name_variants: list[str] = Field(default_factory=list)
    linked_authors: list[str] = Field(default_factory=list)
    normalization_notes: list[str] = Field(default_factory=list)
    identifiers: list[Identifier] = Field(default_factory=list)
    provenance: list[ProvenanceEntry] = Field(default_factory=list)


class Person(BaseModel):
    full_name: str
    given_name: str | None = None
    family_name: str | None = None
    identifiers: list[Identifier] = Field(default_factory=list)
    affiliations: list[str] = Field(default_factory=list)
    name_variants: list[str] = Field(default_factory=list)
    normalization_notes: list[str] = Field(default_factory=list)
    provenance: list[ProvenanceEntry] = Field(default_factory=list)


class Publication(BaseModel):
    title: str | None = None
    journal: str | None = None
    publisher: str | None = None
    published_year: int | None = None
    published_date: str | None = None
    publication_type: str | None = None
    volume: str | None = None
    issue: str | None = None
    pages: str | None = None
    language: str | None = None
    abstract: str | None = None
    open_access_status: str | None = None
    open_access_url: str | None = None
    license: str | None = None
    record_status: str | None = None
    is_retracted: bool | None = None
    status_notes: list[str] = Field(default_factory=list)
    reference_count: int | None = None
    cited_by_count: int | None = None
    subjects: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    related_identifiers: list[RelatedIdentifier] = Field(default_factory=list)
    url: str | None = None
    provenance: list[ProvenanceEntry] = Field(default_factory=list)


class FullTextCandidate(BaseModel):
    id: str
    source: str
    source_category: str | None = None
    url: str
    label: str | None = None
    link_type: str = "unknown"
    format: str | None = None
    access_status: str = "unknown"
    is_best_candidate: bool = False
    is_primary_from_source: bool = False
    host_type: str | None = None
    version: str | None = None
    license: str | None = None
    domain: str | None = None
    notes: list[str] = Field(default_factory=list)
    provenance: list[ProvenanceEntry] = Field(default_factory=list)
    raw_fields: dict[str, str | int | bool | None] = Field(default_factory=dict)


class FullTextSummary(BaseModel):
    has_any_full_text_candidate: bool = False
    best_candidate: FullTextCandidate | None = None
    candidate_count: int = 0
    open_candidate_count: int = 0
    likely_open_candidate_count: int = 0
    restricted_candidate_count: int = 0
    sources_with_candidates: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class FullTextSourceResult(BaseModel):
    source: str
    success: bool
    candidates: list[FullTextCandidate] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    raw_metadata_summary: dict[str, str | int | bool | None] = Field(default_factory=dict)


class FullTextResponseSection(BaseModel):
    summary: FullTextSummary = Field(default_factory=FullTextSummary)
    candidates: list[FullTextCandidate] = Field(default_factory=list)
    source_results: list[FullTextSourceResult] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class SourceResult(BaseModel):
    source: str
    source_category: str | None = None
    status: str
    warnings: list[str] = Field(default_factory=list)
    error: str | None = None
    error_type: str | None = None
    publication: Publication | None = None
    authors: list[Person] = Field(default_factory=list)
    organizations: list[Organization] = Field(default_factory=list)
    identifiers: list[Identifier] = Field(default_factory=list)
    full_text_candidates: list[FullTextCandidate] = Field(default_factory=list)
    citation_metrics: CitationMetrics | None = None
    references: list[ReferenceRecord] = Field(default_factory=list)
    citations: list[CitationRecord] = Field(default_factory=list)
    raw: dict | None = None


class ComparisonField(BaseModel):
    field: str
    status: str
    merged_value: str | int | bool | None = None
    values_by_source: dict[str, str | int | bool | None] = Field(default_factory=dict)


class ComparisonResult(BaseModel):
    fields: list[ComparisonField] = Field(default_factory=list)


class CitationMetrics(BaseModel):
    citation_count: int | None = None
    reference_count: int | None = None


class ReferenceRecord(BaseModel):
    title: str | None = None
    doi: str | None = None
    source: str
    url: str | None = None
    provenance: list[ProvenanceEntry] = Field(default_factory=list)


class CitationRecord(BaseModel):
    title: str | None = None
    doi: str | None = None
    source: str
    url: str | None = None
    provenance: list[ProvenanceEntry] = Field(default_factory=list)


class CitationSourceResult(BaseModel):
    source: str
    status: str
    citation_metrics: CitationMetrics | None = None
    reference_count: int = 0
    citation_count: int = 0
    warnings: list[str] = Field(default_factory=list)
    error: str | None = None


class CitationSummary(BaseModel):
    total_references: int = 0
    total_citations: int = 0
    citation_sources_with_data: list[str] = Field(default_factory=list)


class ResolveResponse(BaseModel):
    normalized_doi: str
    requested_sources: list[str] = Field(default_factory=list)
    selected_comparison_sources: list[str] = Field(default_factory=list)
    selected_enrichment_sources: list[str] = Field(default_factory=list)
    selected_citation_sources: list[str] = Field(default_factory=list)
    selected_fulltext_sources: list[str] = Field(default_factory=list)
    successful_sources: list[str] = Field(default_factory=list)
    failed_sources: list[str] = Field(default_factory=list)
    source_results: list[SourceResult] = Field(default_factory=list)
    publication: Publication | None = None
    authors: list[Person] = Field(default_factory=list)
    organizations: list[Organization] = Field(default_factory=list)
    identifiers: list[Identifier] = Field(default_factory=list)
    comparison: ComparisonResult = Field(default_factory=ComparisonResult)
    full_text: FullTextResponseSection = Field(default_factory=FullTextResponseSection)
    citation_summary: CitationSummary = Field(default_factory=CitationSummary)
    citation_metrics: CitationMetrics = Field(default_factory=CitationMetrics)
    references: list[ReferenceRecord] = Field(default_factory=list)
    citations: list[CitationRecord] = Field(default_factory=list)
    citation_sources: list[CitationSourceResult] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
