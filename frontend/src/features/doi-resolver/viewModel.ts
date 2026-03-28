import type { ComparisonField, Identifier, Organization, Person, ResolveResponse, SourceResult } from "../../types/api";

type IdentifierGroup = {
  publication: Identifier[];
  authors: Identifier[];
  organizations: Identifier[];
};

const PUBLICATION_TYPES = new Set(["doi", "issn", "pmid", "pmcid", "openalex"]);
const AUTHOR_TYPES = new Set(["orcid", "openalex_author", "isni", "researcherid", "scopus_author_id"]);
const ORGANIZATION_TYPES = new Set(["ror", "openalex_institution", "grid", "organization_id"]);

export type AuthorCardView = {
  displayName: string;
  affiliations: string[];
  identifiers: Identifier[];
  sources: string[];
  nameVariants: string[];
  normalizationNotes: string[];
  confidenceLabel: "High confidence merge" | "Single-source record";
};

export type OrganizationCardView = {
  displayName: string;
  country?: string | null;
  linkedAuthors: string[];
  identifiers: Identifier[];
  sources: string[];
  nameVariants: string[];
  normalizationNotes: string[];
  confidenceLabel: "High confidence merge" | "Single-source record";
};

export function groupIdentifiers(identifiers: Identifier[]): IdentifierGroup {
  const groups: IdentifierGroup = { publication: [], authors: [], organizations: [] };
  for (const identifier of identifiers) {
    const type = identifier.type.toLowerCase();
    if (AUTHOR_TYPES.has(type)) {
      groups.authors.push(identifier);
      continue;
    }
    if (ORGANIZATION_TYPES.has(type)) {
      groups.organizations.push(identifier);
      continue;
    }
    if (PUBLICATION_TYPES.has(type)) {
      groups.publication.push(identifier);
      continue;
    }
    groups.publication.push(identifier);
  }
  return groups;
}

export function sourceStatusLabel(status: string): "success" | "partial" | "failed" {
  if (status === "success") {
    return "success";
  }
  if (status === "error") {
    return "failed";
  }
  return "partial";
}

export function countSourceFields(source: SourceResult): number {
  let count = 0;
  if (source.publication?.title) count += 1;
  if (source.publication?.journal) count += 1;
  if (source.publication?.publisher) count += 1;
  if (source.publication?.published_year) count += 1;
  if (source.publication?.open_access_status) count += 1;
  if (source.publication?.abstract) count += 1;
  if (source.authors.length > 0) count += 1;
  if (source.organizations.length > 0) count += 1;
  if (source.identifiers.length > 0) count += 1;
  if (source.full_text_candidates.length > 0) count += 1;
  if (source.references.length > 0) count += 1;
  if (source.citations.length > 0) count += 1;
  if ((source.citation_metrics?.citation_count ?? null) !== null || (source.citation_metrics?.reference_count ?? null) !== null) {
    count += 1;
  }
  return count;
}

export function sourceHighlights(source: SourceResult): string[] {
  const highlights: string[] = [];
  if (source.publication?.title) highlights.push("Title");
  if (source.publication?.publisher) highlights.push("Publisher");
  if (source.publication?.open_access_status) highlights.push(`OA: ${source.publication.open_access_status}`);
  if (source.authors.length > 0) highlights.push(`${source.authors.length} authors`);
  if (source.organizations.length > 0) highlights.push(`${source.organizations.length} organizations`);
  if (source.identifiers.length > 0) highlights.push(`${source.identifiers.length} identifiers`);
  if (source.full_text_candidates.length > 0) highlights.push(`${source.full_text_candidates.length} full text links`);
  if (source.references.length > 0) highlights.push(`${source.references.length} references`);
  if (source.citations.length > 0) highlights.push(`${source.citations.length} citations`);
  if ((source.citation_metrics?.citation_count ?? null) !== null) highlights.push(`Citations metric: ${source.citation_metrics?.citation_count}`);
  if ((source.citation_metrics?.reference_count ?? null) !== null) highlights.push(`References metric: ${source.citation_metrics?.reference_count}`);
  return highlights;
}

export function comparisonTone(status: string): "neutral" | "success" | "danger" {
  if (status === "exact_match") return "success";
  if (status === "conflict") return "danger";
  return "neutral";
}

export function comparisonBySource(field: ComparisonField, source: string): string {
  const value = field.values_by_source[source];
  return value === null || value === undefined || String(value).trim() === "" ? "-" : String(value);
}

export function countSuccessfulSources(result: ResolveResponse): number {
  return result.source_results.filter((source) => source.status === "success").length;
}

export function hasConflicts(result: ResolveResponse): boolean {
  return result.comparison.fields.some((field) => field.status === "conflict");
}

export type SourceUiStatus = "found" | "not_found" | "failed" | "skipped";

export function sourceUiStatus(source: SourceResult): SourceUiStatus {
  if (source.status === "success") {
    if (source.source_category === "citation") {
      const hasRecords = source.references.length > 0 || source.citations.length > 0;
      const hasPositiveMetrics =
        (source.citation_metrics?.reference_count ?? 0) > 0 || (source.citation_metrics?.citation_count ?? 0) > 0;
      if (!hasRecords && !hasPositiveMetrics) return "not_found";
    }
    if (source.source_category === "fulltext" && source.full_text_candidates.length === 0) return "not_found";
    return "found";
  }
  if (source.status === "skipped") return "skipped";
  if (source.error_type === "not_found") return "not_found";
  return "failed";
}


export function fullTextAccessTone(accessStatus: string): "success" | "warning" | "danger" | "neutral" {
  if (accessStatus === "open") return "success";
  if (accessStatus === "likely_open") return "warning";
  if (accessStatus === "restricted") return "danger";
  return "neutral";
}

export function sourceUiTone(source: SourceResult): "success" | "warning" | "neutral" | "danger" {
  const status = sourceUiStatus(source);
  if (status === "found") return "success";
  if (status === "not_found") return "warning";
  if (status === "failed") return "danger";
  return "neutral";
}

export function sourceStatusCounts(result: ResolveResponse): Record<SourceUiStatus, number> {
  const counts: Record<SourceUiStatus, number> = { found: 0, not_found: 0, failed: 0, skipped: 0 };
  for (const source of result.source_results) {
    counts[sourceUiStatus(source)] += 1;
  }
  return counts;
}

export function prepareAuthorCards(authors: Person[]): AuthorCardView[] {
  const buckets = new Map<string, Person[]>();

  for (const author of authors) {
    const key = authorKey(author);
    const existing = buckets.get(key);
    if (existing) {
      existing.push(author);
    } else {
      buckets.set(key, [author]);
    }
  }

  const cards: AuthorCardView[] = [];
  for (const people of buckets.values()) {
    const names = uniqueValues(people.map((person) => person.full_name));
    const sources = uniqueValues(people.flatMap((person) => person.provenance.map((entry) => entry.source)));
    const affiliations = uniqueValues(people.flatMap((person) => person.affiliations));
    const identifiers = dedupeIdentifiers(people.flatMap((person) => person.identifiers));
    const displayName = names[0] ?? "Unknown";

    cards.push({
      displayName,
      affiliations,
      identifiers,
      sources,
      nameVariants: names,
      normalizationNotes: uniqueValues(people.flatMap((person) => person.normalization_notes)),
      confidenceLabel: sources.length > 1 || identifiers.some((identifier) => identifier.type.toLowerCase() === "orcid")
        ? "High confidence merge"
        : "Single-source record",
    });
  }

  return cards.sort((a, b) => a.displayName.localeCompare(b.displayName));
}

export function prepareOrganizationCards(organizations: Organization[]): OrganizationCardView[] {
  return organizations
    .map((organization): OrganizationCardView => {
      const sources = uniqueValues(organization.provenance.map((entry) => entry.source));
      const identifiers = dedupeIdentifiers(organization.identifiers);
      const confidenceLabel: OrganizationCardView["confidenceLabel"] =
        sources.length > 1 || identifiers.some((identifier) => identifier.type.toLowerCase() === "ror")
          ? "High confidence merge"
          : "Single-source record";
      return {
        displayName: organization.name,
        country: organization.country,
        linkedAuthors: uniqueValues(organization.linked_authors),
        identifiers,
        sources,
        nameVariants: uniqueValues(organization.name_variants),
        normalizationNotes: uniqueValues(organization.normalization_notes),
        confidenceLabel,
      };
    })
    .sort((a, b) => a.displayName.localeCompare(b.displayName));
}

function authorKey(author: Person): string {
  const orcid = author.identifiers.find((identifier) => identifier.type.toLowerCase() === "orcid")?.value;
  if (orcid) {
    return `orcid:${normalizeText(orcid)}`;
  }
  return `name:${normalizePersonSignature(author.full_name)}`;
}

function normalizePersonSignature(value: string): string {
  const cleaned = normalizeText(value)
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[^\w\s-]/g, " ");
  const titleTokens = new Set(["dr", "doctor", "prof", "professor", "mr", "mrs", "ms"]);
  const tokens = cleaned.split(/\s+/).filter((token) => token.length > 0 && !titleTokens.has(token));
  if (tokens.length === 0) return "";
  if (tokens.length === 1) return tokens[0];
  const first = tokens[0];
  const last = tokens[tokens.length - 1];
  return `${first[0]} ${last}`;
}

function normalizeText(value: string): string {
  return value.trim().toLowerCase().replace(/\s+/g, " ");
}

function uniqueValues(values: string[]): string[] {
  return [...new Set(values.map((value) => value.trim()).filter((value) => value.length > 0))];
}

function dedupeIdentifiers(identifiers: Identifier[]): Identifier[] {
  const seen = new Set<string>();
  const result: Identifier[] = [];
  for (const identifier of identifiers) {
    const key = `${identifier.type.toLowerCase()}::${identifier.value.toLowerCase()}`;
    if (seen.has(key)) continue;
    seen.add(key);
    result.push(identifier);
  }
  return result;
}
