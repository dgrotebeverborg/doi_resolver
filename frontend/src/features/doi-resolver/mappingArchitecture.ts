import type { SourceDefinition } from "../../types/api";

export type MappingField = {
  id: string;
  label: string;
  normalizedPath: string;
  pureTarget: string | null;
  sourceIds: string[];
};

export const MAPPING_FIELDS: MappingField[] = [
  { id: "title", label: "Title", normalizedPath: "publication.title", pureTarget: "title.value", sourceIds: ["crossref", "openalex", "unpaywall", "datacite", "europepmc", "pure", "semantic_scholar"] },
  { id: "journal", label: "Journal", normalizedPath: "publication.journal", pureTarget: "journalAssociation.title.title", sourceIds: ["crossref", "openalex", "datacite", "europepmc", "pure"] },
  { id: "publisher", label: "Publisher", normalizedPath: "publication.publisher", pureTarget: "publisher", sourceIds: ["crossref", "unpaywall", "datacite", "pure"] },
  { id: "published_year", label: "Published Year", normalizedPath: "publication.published_year", pureTarget: "publicationStatuses[].publicationDate.year", sourceIds: ["crossref", "openalex", "unpaywall", "datacite", "europepmc", "pure"] },
  { id: "published_date", label: "Published Date", normalizedPath: "publication.published_date", pureTarget: "publicationStatuses[].publicationDate", sourceIds: ["openalex", "datacite", "europepmc", "pure"] },
  { id: "publication_type", label: "Publication Type", normalizedPath: "publication.publication_type", pureTarget: null, sourceIds: ["crossref", "openalex", "unpaywall", "datacite", "europepmc", "pure"] },
  { id: "abstract", label: "Abstract", normalizedPath: "publication.abstract", pureTarget: "abstract", sourceIds: ["crossref", "openalex", "europepmc", "semantic_scholar", "pure"] },
  { id: "volume", label: "Volume", normalizedPath: "publication.volume", pureTarget: "volume", sourceIds: ["crossref", "openalex", "datacite", "europepmc", "pure"] },
  { id: "issue", label: "Issue", normalizedPath: "publication.issue", pureTarget: "journalNumber", sourceIds: ["crossref", "openalex", "datacite", "europepmc", "pure"] },
  { id: "pages", label: "Pages", normalizedPath: "publication.pages", pureTarget: "pages", sourceIds: ["crossref", "datacite", "europepmc", "pure"] },
  { id: "open_access_status", label: "OA Status", normalizedPath: "publication.open_access_status", pureTarget: "electronicVersions[].accessType", sourceIds: ["openalex", "unpaywall", "europepmc", "pure"] },
  { id: "license", label: "License", normalizedPath: "publication.license", pureTarget: "electronicVersions[].licenseType", sourceIds: ["unpaywall", "datacite", "europepmc", "pure"] },
  { id: "language", label: "Language", normalizedPath: "publication.language", pureTarget: "language", sourceIds: ["crossref", "openalex", "datacite", "europepmc", "pure"] },
  { id: "subjects", label: "Subjects", normalizedPath: "publication.subjects[]", pureTarget: "keywordGroups[].keywords[].freeKeywords[]", sourceIds: ["openalex", "crossref", "datacite", "europepmc"] },
  { id: "keywords", label: "Keywords", normalizedPath: "publication.keywords[]", pureTarget: "keywordGroups[].keywords[].freeKeywords[]", sourceIds: ["openalex", "crossref", "datacite", "europepmc"] },
  { id: "persons", label: "Persons", normalizedPath: "authors[]", pureTarget: "contributors[] (internal/external)", sourceIds: ["crossref", "openalex", "datacite", "europepmc", "orcid", "pure", "semantic_scholar"] },
  { id: "organizations", label: "Organizations", normalizedPath: "organizations[]", pureTarget: "organizations[] / externalOrganizations[]", sourceIds: ["openalex", "datacite", "europepmc", "ror", "pure"] },
  { id: "identifiers", label: "Identifiers", normalizedPath: "identifiers[]", pureTarget: "identifiers[]", sourceIds: ["crossref", "openalex", "unpaywall", "datacite", "europepmc", "orcid", "ror", "semantic_scholar", "pure"] },
  { id: "references", label: "References", normalizedPath: "references[]", pureTarget: null, sourceIds: ["semantic_scholar", "opencitations"] },
  { id: "citations", label: "Citations", normalizedPath: "citations[]", pureTarget: null, sourceIds: ["semantic_scholar", "opencitations"] },
  { id: "full_text", label: "Full Text Candidates", normalizedPath: "full_text.candidates[]", pureTarget: "electronicVersions[] (manual review)", sourceIds: ["unpaywall", "europepmc", "core", "crossref"] },
];

export function sourceLabel(sourceId: string, sources: SourceDefinition[]): string {
  return sources.find((source) => source.id === sourceId)?.label ?? sourceId;
}
