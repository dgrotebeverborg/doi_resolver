import type { FullTextCandidate, Identifier, Person, ResolveResponse } from "../../types/api";

const UPDATABLE_PUBLICATION_FIELDS = new Set([
  "title",
  "journal",
  "abstract",
  "volume",
  "issue",
  "pages",
  "open_access_status",
  "license",
  "keywords",
  "subjects",
  "language",
  "published_year",
  "published_date",
]);

const NON_PUBLICATION_IDENTIFIER_TYPES = new Set([
  "issn",
  "eissn",
  "journal_issn",
]);

export type PublicationSuggestion = {
  id: string;
  field: string;
  value: string;
  sources: string[];
  autoSelectable: boolean;
};

export type PersonSuggestion = {
  id: string;
  fullName: string;
  identifiers: Identifier[];
  affiliations: string[];
  sources: string[];
  autoSelectable: boolean;
};

export type OrganizationSuggestion = {
  id: string;
  name: string;
  linkedPersons: string[];
  identifiers: Identifier[];
  sources: string[];
  autoSelectable: boolean;
};

export type IdentifierSuggestion = {
  id: string;
  type: string;
  value: string;
  url?: string | null;
  sources: string[];
  autoSelectable: boolean;
};

export type FullTextSuggestion = {
  id: string;
  url: string;
  label: string;
  source?: string | null;
  linkType?: string | null;
  format?: string | null;
  accessStatus?: string | null;
  license?: string | null;
  sources: string[];
  autoSelectable: boolean;
};

export type PdfAttachSuggestion = FullTextSuggestion & {
  quality: "direct" | "likely" | "weak";
  score: number;
  reason: string;
};

export type PureEnrichmentSuggestions = {
  pureAvailable: boolean;
  pureStatus: string;
  publication: PublicationSuggestion[];
  identifiers: IdentifierSuggestion[];
  fullTextCandidates: FullTextSuggestion[];
  persons: PersonSuggestion[];
  organizations: OrganizationSuggestion[];
};

export type SelectedPureEnrichmentPayload = {
  doi: string;
  publication: Record<string, string>;
  identifiers: Array<{ type: string; value: string; url?: string | null; sources: string[] }>;
  full_text_candidates: Array<{
    url: string;
    source?: string | null;
    label?: string | null;
    link_type?: string | null;
    format?: string | null;
    access_status?: string | null;
    license?: string | null;
    sources: string[];
  }>;
  persons: Array<{ name: string; identifiers: Identifier[]; sources: string[] }>;
  organizations: Array<{ name: string; identifiers: Identifier[]; sources: string[] }>;
};

export function buildPureEnrichmentSuggestions(result: ResolveResponse): PureEnrichmentSuggestions {
  const pureSource = result.source_results.find((item) => item.source === "pure");
  const pureAvailable = !!pureSource && pureSource.status === "success";
  const pureStatus = pureSource?.status ?? "not_selected";
  const purePublication = pureSource?.publication;

  const publicationSuggestions = result.comparison.fields
    .map((field): PublicationSuggestion | null => {
      if (!UPDATABLE_PUBLICATION_FIELDS.has(field.field)) return null;
      const pureValue = field.values_by_source["pure"];
      const otherValues = Object.entries(field.values_by_source)
        .filter(([source, value]) => source !== "pure" && hasValue(value))
        .map(([source, value]) => ({ source, value: String(value) }));
      if (hasValue(pureValue) || otherValues.length === 0) return null;
      const merged = toDisplay(field.merged_value);
      if (!merged) return null;
      const distinctValues = new Set(otherValues.map((item) => normalizeValue(item.value)));
      const sourceCount = new Set(otherValues.map((item) => item.source)).size;
      return {
        id: `publication:${field.field}`,
        field: field.field,
        value: merged,
        sources: [...new Set(otherValues.map((item) => item.source))],
        autoSelectable: sourceCount >= 2 && field.status !== "conflict" && distinctValues.size === 1,
      };
    })
    .filter((item): item is PublicationSuggestion => item !== null);

  const purePersonKeys = new Set(
    (pureSource?.authors ?? [])
      .map((person) => personSignature(person.full_name))
      .filter((item) => item.length > 0),
  );
  const pureOrgKeys = new Set(
    (pureSource?.organizations ?? [])
      .map((org) => normalizeName(org.name))
      .filter((item) => item.length > 0),
  );
  const pureIdentifierKeys = new Set(
    (pureSource?.identifiers ?? []).map((item) => identifierKey(item.type, item.value)),
  );

  const personMap = new Map<string, PersonSuggestion>();
  for (const source of result.source_results) {
    if (source.source === "pure" || source.status !== "success") continue;
    for (const person of source.authors) {
      const key = personSignature(person.full_name);
      if (!key || purePersonKeys.has(key)) continue;
      const existing = personMap.get(key);
      if (!existing) {
        personMap.set(key, {
          id: `person:${key}`,
          fullName: person.full_name,
          identifiers: [...person.identifiers],
          affiliations: [...person.affiliations],
          sources: [source.source],
          autoSelectable: false,
        });
        continue;
      }
      existing.identifiers = dedupeIdentifiers([...existing.identifiers, ...person.identifiers]);
      existing.affiliations = uniqueValues([...existing.affiliations, ...person.affiliations]);
      existing.sources = uniqueValues([...existing.sources, source.source]);
      existing.autoSelectable = existing.sources.length >= 2;
      if (person.full_name.length > existing.fullName.length) {
        existing.fullName = person.full_name;
      }
    }
  }

  const organizationMap = new Map<string, OrganizationSuggestion>();
  for (const source of result.source_results) {
    if (source.source === "pure" || source.status !== "success") continue;
    for (const organization of source.organizations) {
      const key = normalizeName(organization.name);
      if (!key || pureOrgKeys.has(key)) continue;
      const existing = organizationMap.get(key);
      if (!existing) {
        organizationMap.set(key, {
          id: `organization:${key}`,
          name: organization.name,
          linkedPersons: [...organization.linked_authors],
          identifiers: [...organization.identifiers],
          sources: [source.source],
          autoSelectable: false,
        });
        continue;
      }
      existing.linkedPersons = uniqueValues([...existing.linkedPersons, ...organization.linked_authors]);
      existing.identifiers = dedupeIdentifiers([...existing.identifiers, ...organization.identifiers]);
      existing.sources = uniqueValues([...existing.sources, source.source]);
      existing.autoSelectable = existing.sources.length >= 2;
    }
  }

  const identifierMap = new Map<string, IdentifierSuggestion>();
  for (const source of result.source_results) {
    if (source.source === "pure" || source.status !== "success") continue;
    for (const identifier of source.identifiers) {
      const key = identifierKey(identifier.type, identifier.value);
      if (!key || pureIdentifierKeys.has(key)) continue;
      if (NON_PUBLICATION_IDENTIFIER_TYPES.has(identifier.type.trim().toLowerCase())) continue;
      const existing = identifierMap.get(key);
      const sources = uniqueValues([source.source, ...identifier.provenance.map((item) => item.source)]);
      if (!existing) {
        identifierMap.set(key, {
          id: `identifier:${key}`,
          type: identifier.type,
          value: identifier.value,
          url: identifier.url ?? null,
          sources,
          autoSelectable: sources.length >= 2,
        });
        continue;
      }
      existing.sources = uniqueValues([...existing.sources, ...sources]);
      existing.autoSelectable = existing.sources.length >= 2;
      if (!existing.url && identifier.url) existing.url = identifier.url;
    }
  }

  const fullTextMap = new Map<string, FullTextSuggestion>();
  for (const candidate of result.full_text.candidates) {
    if (!isLikelyPdfCandidate(candidate)) continue;
    const normalizedUrl = normalizeUrlKey(candidate.url);
    if (!normalizedUrl) continue;
    const key = `full_text:${normalizedUrl}`;
    const existing = fullTextMap.get(key);
    const sources = uniqueValues(
      [candidate.source, ...candidate.provenance.map((item) => item.source)]
        .map((item) => item ?? "")
        .filter((item) => item.length > 0),
    );
    if (!existing) {
      fullTextMap.set(key, {
        id: key,
        url: candidate.url,
        label: fullTextLabel(candidate),
        source: candidate.source,
        linkType: candidate.link_type ?? null,
        format: candidate.format ?? null,
        accessStatus: candidate.access_status ?? null,
        license: candidate.license ?? null,
        sources: uniqueValues(sources),
        autoSelectable: isSafeFullTextCandidate(candidate) && sources.length >= 1,
      });
      continue;
    }
    existing.sources = uniqueValues([...existing.sources, ...sources]);
    existing.autoSelectable = existing.autoSelectable || isSafeFullTextCandidate(candidate);
    if (!existing.accessStatus && candidate.access_status) existing.accessStatus = candidate.access_status;
    if (!existing.license && candidate.license) existing.license = candidate.license;
  }

  return {
    pureAvailable,
    pureStatus,
    publication: publicationSuggestions,
    identifiers: [...identifierMap.values()].sort((a, b) => a.type.localeCompare(b.type) || a.value.localeCompare(b.value)),
    fullTextCandidates: [...fullTextMap.values()].sort((a, b) => a.url.localeCompare(b.url)),
    persons: [...personMap.values()].sort((a, b) => a.fullName.localeCompare(b.fullName)),
    organizations: [...organizationMap.values()].sort((a, b) => a.name.localeCompare(b.name)),
  };
}

export function buildSelectedPureEnrichmentPayload(
  result: ResolveResponse,
  suggestions: PureEnrichmentSuggestions,
  selected: Set<string>,
): SelectedPureEnrichmentPayload {
  const publication: Record<string, string> = {};
  const identifiers: Array<{ type: string; value: string; url?: string | null; sources: string[] }> = [];
  const full_text_candidates: Array<{
    url: string;
    source?: string | null;
    label?: string | null;
    link_type?: string | null;
    format?: string | null;
    access_status?: string | null;
    license?: string | null;
    sources: string[];
  }> = [];
  const persons: Array<{ name: string; identifiers: Identifier[]; sources: string[] }> = [];
  const organizations: Array<{ name: string; identifiers: Identifier[]; sources: string[] }> = [];

  for (const field of suggestions.publication) {
    if (!selected.has(field.id)) continue;
    publication[field.field] = field.value;
  }
  for (const identifier of suggestions.identifiers) {
    if (!selected.has(identifier.id)) continue;
    identifiers.push({
      type: identifier.type,
      value: identifier.value,
      url: identifier.url ?? null,
      sources: identifier.sources,
    });
  }
  for (const candidate of suggestions.fullTextCandidates) {
    if (!selected.has(candidate.id)) continue;
    full_text_candidates.push({
      url: candidate.url,
      source: candidate.source ?? null,
      label: candidate.label,
      link_type: candidate.linkType ?? null,
      format: candidate.format ?? null,
      access_status: candidate.accessStatus ?? null,
      license: candidate.license ?? null,
      sources: candidate.sources,
    });
  }
  for (const person of suggestions.persons) {
    if (!selected.has(person.id)) continue;
    persons.push({ name: person.fullName, identifiers: person.identifiers, sources: person.sources });
  }
  for (const org of suggestions.organizations) {
    if (!selected.has(org.id)) continue;
    organizations.push({ name: org.name, identifiers: org.identifiers, sources: org.sources });
  }

  return {
    doi: result.normalized_doi,
    publication,
    identifiers,
    full_text_candidates,
    persons,
    organizations,
  };
}

export function buildPdfAttachSuggestions(
  suggestions: PureEnrichmentSuggestions,
): {
  candidates: PdfAttachSuggestion[];
  attachable: PdfAttachSuggestion[];
  risky: PdfAttachSuggestion[];
  filteredOut: PdfAttachSuggestion[];
} {
  const candidates = suggestions.fullTextCandidates
    .map((candidate) => {
      const { quality, score, reason } = scorePdfAttachCandidate(candidate);
      return { ...candidate, quality, score, reason };
    })
    .sort((a, b) => b.score - a.score || a.url.localeCompare(b.url));

  return {
    candidates,
    attachable: candidates.filter((item) => item.quality === "direct"),
    risky: candidates.filter((item) => item.quality !== "direct"),
    filteredOut: candidates.filter((item) => item.quality === "weak"),
  };
}

function normalizeValue(value: string): string {
  return value.trim().toLowerCase().replace(/\s+/g, " ");
}

function toDisplay(value: string | number | boolean | null | undefined): string | null {
  if (!hasValue(value)) return null;
  return String(value).trim();
}

function hasValue(value: string | number | boolean | null | undefined): boolean {
  if (value === null || value === undefined) return false;
  if (typeof value === "string") return value.trim().length > 0;
  return true;
}

function personSignature(name: string): string {
  const normalized = normalizeName(name).replace(/[^\w\s-]/g, " ");
  const tokens = normalized.split(/\s+/).filter(Boolean);
  if (tokens.length === 0) return "";
  if (tokens.length === 1) return tokens[0];
  const first = tokens[0];
  const last = tokens[tokens.length - 1];
  return `${first[0]} ${last}`;
}

function normalizeName(value: string): string {
  return value
    .trim()
    .toLowerCase()
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/\s+/g, " ");
}

function uniqueValues(values: string[]): string[] {
  return [...new Set(values.map((item) => item.trim()).filter((item) => item.length > 0))];
}

function dedupeIdentifiers(identifiers: Identifier[]): Identifier[] {
  const seen = new Set<string>();
  const out: Identifier[] = [];
  for (const item of identifiers) {
    const key = `${item.type.toLowerCase()}::${item.value.toLowerCase()}`;
    if (seen.has(key)) continue;
    seen.add(key);
    out.push(item);
  }
  return out;
}

function identifierKey(type: string, value: string): string {
  const t = type.trim().toLowerCase();
  const v = value.trim().toLowerCase();
  return t && v ? `${t}:${v}` : "";
}

function isSafeFullTextCandidate(candidate: FullTextCandidate): boolean {
  const access = (candidate.access_status ?? "unknown").toLowerCase();
  return access === "open" || access === "likely_open";
}

function fullTextLabel(candidate: FullTextCandidate): string {
  const parts = [candidate.format, candidate.link_type, candidate.access_status].filter(Boolean);
  if (parts.length === 0) return candidate.domain ?? candidate.url;
  return parts.join(" • ");
}

function normalizeUrlKey(url: string): string {
  return url.trim().toLowerCase();
}

function isLikelyPdfCandidate(candidate: FullTextCandidate): boolean {
  const access = (candidate.access_status ?? "unknown").toLowerCase();
  if (access !== "open" && access !== "likely_open") return false;
  const format = (candidate.format ?? "").toLowerCase();
  const linkType = (candidate.link_type ?? "").toLowerCase();
  const url = candidate.url.toLowerCase();
  return format.includes("pdf") || linkType.includes("pdf") || url.endsWith(".pdf");
}

function scorePdfAttachCandidate(candidate: FullTextSuggestion): {
  quality: "direct" | "likely" | "weak";
  score: number;
  reason: string;
} {
  let score = 0;
  const format = (candidate.format ?? "").toLowerCase();
  const linkType = (candidate.linkType ?? "").toLowerCase();
  const url = candidate.url.toLowerCase();

  if (format.includes("pdf")) score += 4;
  if (linkType.includes("pdf")) score += 4;
  if (url.endsWith(".pdf")) score += 5;
  if (url.includes("/pdf") || url.includes("download=pdf") || url.includes("format=pdf")) score += 2;
  if (linkType.includes("landing") || linkType.includes("page") || linkType.includes("repository")) score -= 2;
  if ((url.includes("/article/") || url.includes("/doi/") || url.includes("/abs/")) && !url.endsWith(".pdf")) score -= 2;

  if (score >= 5) {
    return { quality: "direct", score, reason: "Likely direct PDF download." };
  }
  if (score >= 2) {
    return { quality: "likely", score, reason: "Possible PDF; may still resolve to a landing page." };
  }
  return { quality: "weak", score, reason: "Weak PDF signal; excluded from auto-attach." };
}
