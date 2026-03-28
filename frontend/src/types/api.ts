export type ProvenanceEntry = {
  source: string;
  field: string;
  value?: string | null;
  note?: string | null;
};

export type SourceCategory = "comparison" | "enrichment" | "citation" | "fulltext";

export type SourceDefinition = {
  id: string;
  label: string;
  description: string;
  category: SourceCategory;
  default_enabled: boolean;
  visible_in_comparison: boolean;
  visible_in_citations: boolean;
  visible_in_enrichment: boolean;
  visible_in_fulltext: boolean;
};

export type Identifier = {
  type: string;
  value: string;
  url?: string | null;
  provenance: ProvenanceEntry[];
};

export type RelatedIdentifier = {
  relation_type: string;
  identifier_type: string;
  value: string;
  url?: string | null;
  provenance: ProvenanceEntry[];
};

export type Publication = {
  title?: string | null;
  journal?: string | null;
  publisher?: string | null;
  published_year?: number | null;
  published_date?: string | null;
  publication_type?: string | null;
  volume?: string | null;
  issue?: string | null;
  pages?: string | null;
  language?: string | null;
  abstract?: string | null;
  open_access_status?: string | null;
  open_access_url?: string | null;
  license?: string | null;
  record_status?: string | null;
  is_retracted?: boolean | null;
  status_notes: string[];
  reference_count?: number | null;
  cited_by_count?: number | null;
  subjects: string[];
  keywords: string[];
  related_identifiers: RelatedIdentifier[];
  url?: string | null;
  provenance: ProvenanceEntry[];
};

export type Person = {
  full_name: string;
  given_name?: string | null;
  family_name?: string | null;
  identifiers: Identifier[];
  affiliations: string[];
  name_variants: string[];
  normalization_notes: string[];
  provenance: ProvenanceEntry[];
};

export type Organization = {
  name: string;
  country?: string | null;
  name_variants: string[];
  linked_authors: string[];
  normalization_notes: string[];
  identifiers: Identifier[];
  provenance: ProvenanceEntry[];
};

export type SourceResult = {
  source: string;
  source_category?: SourceCategory | null;
  status: string;
  warnings: string[];
  error?: string | null;
  error_type?: string | null;
  publication?: Publication | null;
  authors: Person[];
  organizations: Organization[];
  identifiers: Identifier[];
  full_text_candidates: FullTextCandidate[];
  citation_metrics?: CitationMetrics | null;
  references: ReferenceRecord[];
  citations: CitationRecord[];
  raw?: Record<string, unknown> | null;
};

export type CitationMetrics = {
  citation_count?: number | null;
  reference_count?: number | null;
};

export type ReferenceRecord = {
  title?: string | null;
  doi?: string | null;
  source: string;
  url?: string | null;
  provenance: ProvenanceEntry[];
};

export type CitationRecord = {
  title?: string | null;
  doi?: string | null;
  source: string;
  url?: string | null;
  provenance: ProvenanceEntry[];
};

export type CitationSourceResult = {
  source: string;
  status: string;
  citation_metrics?: CitationMetrics | null;
  reference_count: number;
  citation_count: number;
  warnings: string[];
  error?: string | null;
};

export type CitationSummary = {
  total_references: number;
  total_citations: number;
  citation_sources_with_data: string[];
};

export type FullTextCandidate = {
  id: string;
  source: string;
  source_category?: SourceCategory | null;
  url: string;
  label?: string | null;
  link_type: string;
  format?: string | null;
  access_status: "open" | "likely_open" | "restricted" | "unknown";
  is_best_candidate: boolean;
  is_primary_from_source: boolean;
  host_type?: string | null;
  version?: string | null;
  license?: string | null;
  domain?: string | null;
  notes: string[];
  provenance: ProvenanceEntry[];
  raw_fields: Record<string, string | number | boolean | null>;
};

export type FullTextSummary = {
  has_any_full_text_candidate: boolean;
  best_candidate?: FullTextCandidate | null;
  candidate_count: number;
  open_candidate_count: number;
  likely_open_candidate_count: number;
  restricted_candidate_count: number;
  sources_with_candidates: string[];
  warnings: string[];
};

export type FullTextSourceResult = {
  source: string;
  success: boolean;
  candidates: FullTextCandidate[];
  warnings: string[];
  raw_metadata_summary: Record<string, string | number | boolean | null>;
};

export type FullTextResponseSection = {
  summary: FullTextSummary;
  candidates: FullTextCandidate[];
  source_results: FullTextSourceResult[];
  warnings: string[];
};

export type ComparisonField = {
  field: string;
  status: string;
  merged_value?: string | number | boolean | null;
  values_by_source: Record<string, string | number | boolean | null>;
};

export type ComparisonResult = {
  fields: ComparisonField[];
};

export type ResolveResponse = {
  normalized_doi: string;
  requested_sources: string[];
  selected_comparison_sources: string[];
  selected_enrichment_sources: string[];
  selected_citation_sources: string[];
  selected_fulltext_sources: string[];
  successful_sources: string[];
  failed_sources: string[];
  source_results: SourceResult[];
  publication?: Publication | null;
  authors: Person[];
  organizations: Organization[];
  identifiers: Identifier[];
  comparison: ComparisonResult;
  full_text: FullTextResponseSection;
  citation_summary: CitationSummary;
  citation_metrics: CitationMetrics;
  references: ReferenceRecord[];
  citations: CitationRecord[];
  citation_sources: CitationSourceResult[];
  warnings: string[];
  errors: string[];
};

export type PureSelectedIdentifier = {
  type: string;
  value: string;
  url?: string | null;
  sources?: string[];
};

export type PureSelectedFullTextCandidate = {
  url: string;
  source?: string | null;
  label?: string | null;
  link_type?: string | null;
  format?: string | null;
  access_status?: string | null;
  license?: string | null;
  sources: string[];
};

export type PureDryRunPerson = {
  name: string;
  identifiers: PureSelectedIdentifier[];
  sources: string[];
};

export type PureDryRunOrganization = {
  name: string;
  identifiers: PureSelectedIdentifier[];
  sources: string[];
};

export type PureEnrichmentDryRunRequest = {
  doi: string;
  publication: Record<string, string>;
  identifiers: PureSelectedIdentifier[];
  full_text_candidates: PureSelectedFullTextCandidate[];
  persons: PureDryRunPerson[];
  organizations: PureDryRunOrganization[];
};

export type PureEnrichmentUpdateRequest = PureEnrichmentDryRunRequest & {
  pure_uuid?: string | null;
};

export type PureAttachPdfRequest = {
  doi: string;
  pure_uuid?: string | null;
  full_text_candidates: PureSelectedFullTextCandidate[];
  include_weak_pdf_candidates?: boolean;
};

export type PureMatchedEntity = {
  name: string;
  match_kind: string;
  matched_on: string;
  matched_value: string;
  entity_uuid?: string | null;
  entity_system_name?: string | null;
  accepted: boolean;
  sources: string[];
};

export type PureSkippedEntity = {
  name: string;
  entity_type: string;
  reason: string;
  detail: string;
  sources: string[];
};

export type PureUpdatePlanPayload = {
  doi: string;
  publication: Record<string, string>;
  identifiers: PureSelectedIdentifier[];
  full_text_candidates: PureSelectedFullTextCandidate[];
  persons: PureMatchedEntity[];
  organizations: PureMatchedEntity[];
};

export type PureEnrichmentDryRunResponse = {
  doi: string;
  pure_status: string;
  pure_record_found: boolean;
  accepted_publication_fields: number;
  accepted_identifiers: number;
  accepted_full_text_candidates: number;
  accepted_persons: number;
  accepted_organizations: number;
  skipped: PureSkippedEntity[];
  warnings: string[];
  payload: PureUpdatePlanPayload;
};

export type PureEnrichmentUpdateResponse = {
  doi: string;
  pure_uuid?: string | null;
  updated: boolean;
  changed_fields: string[];
  added_identifiers: number;
  added_full_text_candidates: number;
  added_persons: number;
  added_organizations: number;
  skipped: PureSkippedEntity[];
  warnings: string[];
};

export type PureAttachPdfResponse = {
  doi: string;
  pure_uuid?: string | null;
  attached: boolean;
  selection_policy: "safe" | "inclusive";
  selected_pdf_url?: string | null;
  uploaded_filename?: string | null;
  attempted_candidates: Array<{
    url: string;
    quality?: string | null;
    outcome: string;
    detail?: string | null;
    http_status?: number | null;
    content_type?: string | null;
  }>;
  skipped: PureSkippedEntity[];
  warnings: string[];
};
