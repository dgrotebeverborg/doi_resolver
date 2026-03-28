import { useState } from "react";
import type { RelatedIdentifier, ResolveResponse } from "../types/api";
import { Badge } from "./Badge";
import { ComparisonStudio } from "./ComparisonStudio";
import { PureEnrichmentPanel } from "./PureEnrichmentPanel";
import {
  comparisonBySource,
  comparisonTone,
  countSourceFields,
  fullTextAccessTone,
  groupIdentifiers,
  prepareAuthorCards,
  prepareOrganizationCards,
  sourceHighlights,
  sourceStatusLabel,
  sourceUiTone,
  sourceUiStatus,
} from "../features/doi-resolver/viewModel";

const TABS = ["Overview", "Persons", "Organizations", "Identifiers", "Comparison", "Full Text", "Citations", "Pure Update", "Sources"] as const;
type Tab = (typeof TABS)[number];

type Props = {
  result: ResolveResponse;
};

export function ResultsTabs({ result }: Props) {
  const [activeTab, setActiveTab] = useState<Tab>("Overview");
  const tabId = (tab: Tab) => tab.toLowerCase().replace(/\s+/g, "-");
  const groupedIdentifiers = groupIdentifiers(result.identifiers);
  const authorCards = prepareAuthorCards(result.authors);
  const organizationCards = prepareOrganizationCards(result.organizations);
  const sourcesForComparison = result.source_results
    .filter(
      (source) =>
        source.source_category === "comparison" &&
        result.selected_comparison_sources.includes(source.source) &&
        source.status === "success" &&
        !!source.publication,
    )
    .map((source) => source.source);

  return (
    <section className="card">
      <div className="tab-list" role="tablist" aria-label="Result sections">
        {TABS.map((tab) => (
          <button
            key={tab}
            className={`tab ${activeTab === tab ? "tab-active" : ""}`}
            type="button"
            onClick={() => setActiveTab(tab)}
            role="tab"
            aria-selected={activeTab === tab}
            aria-controls={`tab-panel-${tabId(tab)}`}
            id={`tab-${tabId(tab)}`}
          >
            {tab}
          </button>
        ))}
      </div>
      <div className="tab-body" role="tabpanel" id={`tab-panel-${tabId(activeTab)}`} aria-labelledby={`tab-${tabId(activeTab)}`}>
        {activeTab === "Overview" && (
          <div className="overview-grid">
            <article className="mini-card">
              <h4>Publication Metadata</h4>
              <MetadataRow label="Title" value={result.publication?.title} />
              <MetadataRow label="Journal" value={result.publication?.journal} />
              <MetadataRow label="Publisher" value={result.publication?.publisher} />
              <MetadataRow label="Year" value={result.publication?.published_year} />
              <MetadataRow label="Date" value={result.publication?.published_date} />
            </article>
            <article className="mini-card">
              <h4>Publication Facts</h4>
              <MetadataRow label="Type" value={result.publication?.publication_type} />
              <MetadataRow label="Volume" value={result.publication?.volume} />
              <MetadataRow label="Issue" value={result.publication?.issue} />
              <MetadataRow label="Pages" value={result.publication?.pages} />
              <MetadataRow label="Language" value={result.publication?.language} />
              <MetadataRow label="OA status" value={result.publication?.open_access_status} />
              <MetadataRow label="Record status" value={result.publication?.record_status} />
              <MetadataRow label="Retracted" value={result.publication?.is_retracted === null || result.publication?.is_retracted === undefined ? null : result.publication?.is_retracted ? "Yes" : "No"} />
            </article>
            <article className="mini-card">
              <h4>Counts & Links</h4>
              <MetadataRow label="References" value={result.publication?.reference_count} />
              <MetadataRow label="Citations" value={result.publication?.cited_by_count} />
              <MetadataRow label="Record URL" value={result.publication?.url} />
              <MetadataRow label="OA URL" value={result.publication?.open_access_url} />
              <MetadataRow label="License" value={result.publication?.license} />
              <MetadataRow label="Citation refs (network)" value={result.citation_summary.total_references} />
              <MetadataRow label="Citation incoming (network)" value={result.citation_summary.total_citations} />
              <MetadataRow label="Full text candidates" value={result.full_text.summary.candidate_count} />
            </article>
            <article className="mini-card overview-wide">
              <h4>Abstract</h4>
              <p>{result.publication?.abstract ?? "No abstract available in merged metadata."}</p>
            </article>
            <article className="mini-card overview-wide">
              <h4>Topics</h4>
              <TagList label="Subjects" values={result.publication?.subjects ?? []} />
              <TagList label="Keywords" values={result.publication?.keywords ?? []} />
            </article>
            <article className="mini-card overview-wide">
              <h4>Status & Relationships</h4>
              <TagList label="Status notes" values={result.publication?.status_notes ?? []} />
              <RelatedIdentifierList items={result.publication?.related_identifiers ?? []} />
            </article>
          </div>
        )}
        {activeTab === "Persons" && (
          <div className="author-grid">
            {authorCards.map((author, index) => (
              <article key={`${author.displayName}-${index}`} className="mini-card author-card-compact">
                <div className="author-head">
                  <h4>{author.displayName}</h4>
                  <Badge label={author.confidenceLabel === "High confidence merge" ? "combined" : "single"} tone={author.confidenceLabel === "High confidence merge" ? "success" : "neutral"} />
                </div>
                {author.affiliations.length > 0 ? <p>{author.affiliations.join(", ")}</p> : <p className="helper-text">No affiliation found.</p>}
                <p className="helper-text">
                  {author.identifiers.length} identifiers • {author.sources.length} sources
                </p>
                {(author.identifiers.length > 0 || author.sources.length > 0 || author.nameVariants.length > 1 || author.normalizationNotes.length > 0) ? (
                  <details className="author-details">
                    <summary>Details</summary>
                    {author.sources.length > 0 ? (
                      <div className="badge-row">
                        {author.sources.map((source) => (
                          <Badge key={source} label={source} />
                        ))}
                      </div>
                    ) : null}
                    {author.identifiers.length > 0 ? (
                      <div className="badge-row">
                        {author.identifiers.map((identifier, idx) => (
                          <Badge key={idx} label={`${identifier.type.toUpperCase()}: ${identifier.value}`} />
                        ))}
                      </div>
                    ) : null}
                    {author.nameVariants.length > 1 ? (
                      <ul className="inline-list">
                        {author.nameVariants.map((variant) => (
                          <li key={variant}>{variant}</li>
                        ))}
                      </ul>
                    ) : null}
                    {author.normalizationNotes.length > 0 ? (
                      <div>
                        {author.normalizationNotes.map((note, idx) => (
                          <p key={idx} className="helper-text">
                            {note}
                          </p>
                        ))}
                      </div>
                    ) : null}
                  </details>
                ) : null}
              </article>
            ))}
            {authorCards.length === 0 && <p>No persons found.</p>}
          </div>
        )}
        {activeTab === "Organizations" && (
          <div className="author-grid">
            {organizationCards.map((org, index) => (
              <article key={`${org.displayName}-${index}`} className="mini-card author-card-compact">
                <div className="author-head">
                  <h4>{org.displayName}</h4>
                  <Badge
                    label={org.confidenceLabel === "High confidence merge" ? "combined" : "single"}
                    tone={org.confidenceLabel === "High confidence merge" ? "success" : "neutral"}
                  />
                </div>
                {org.country ? <p>{org.country}</p> : <p className="helper-text">No country found.</p>}
                <p className="helper-text">
                  {org.identifiers.length} identifiers • {org.sources.length} sources
                </p>
                {org.linkedAuthors.length > 0 ? (
                  <p className="helper-text">{org.linkedAuthors.length} linked persons</p>
                ) : (
                  <p className="helper-text">No linked persons found.</p>
                )}
                {(org.identifiers.length > 0 || org.sources.length > 0 || org.nameVariants.length > 1 || org.normalizationNotes.length > 0 || org.linkedAuthors.length > 0) ? (
                  <details className="author-details">
                    <summary>Details</summary>
                    {org.sources.length > 0 ? (
                      <div className="badge-row">
                        {org.sources.map((source) => (
                          <Badge key={source} label={source} />
                        ))}
                      </div>
                    ) : null}
                    {org.identifiers.length > 0 ? (
                      <div className="badge-row">
                        {org.identifiers.map((identifier, idx) => (
                          <Badge key={idx} label={`${identifier.type.toUpperCase()}: ${identifier.value}`} />
                        ))}
                      </div>
                    ) : null}
                    {org.linkedAuthors.length > 0 ? (
                      <ul className="inline-list">
                        {org.linkedAuthors.map((personName) => (
                          <li key={personName}>{personName}</li>
                        ))}
                      </ul>
                    ) : null}
                    {org.nameVariants.length > 1 ? (
                      <ul className="inline-list">
                        {org.nameVariants.map((variant) => (
                          <li key={variant}>{variant}</li>
                        ))}
                      </ul>
                    ) : null}
                    {org.normalizationNotes.length > 0 ? (
                      <div>
                        {org.normalizationNotes.map((note, idx) => (
                          <p key={idx} className="helper-text">
                            {note}
                          </p>
                        ))}
                      </div>
                    ) : null}
                  </details>
                ) : null}
              </article>
            ))}
            {organizationCards.length === 0 && <p>No organizations found.</p>}
          </div>
        )}
        {activeTab === "Identifiers" && (
          <div className="identifier-groups">
            <IdentifierGroup title="Publication identifiers" items={groupedIdentifiers.publication} />
            <IdentifierGroup title="Author identifiers" items={groupedIdentifiers.authors} />
            <IdentifierGroup title="Organization identifiers" items={groupedIdentifiers.organizations} />
          </div>
        )}
        {activeTab === "Comparison" && (
          <>
            {sourcesForComparison.length === 0 ? (
              <p className="helper-text">No comparison sources returned usable publication metadata.</p>
            ) : (
              <ComparisonStudio result={result} sourcesForComparison={sourcesForComparison} />
            )}
            <details className="comparison-fallback">
              <summary>Raw comparison table</summary>
              <div className="table-wrap">
                <table className="comparison-table">
                  <thead>
                    <tr>
                      <th scope="col">Field</th>
                      <th scope="col">Merged</th>
                      {sourcesForComparison.map((source) => (
                        <th scope="col" key={source}>
                          {source}
                        </th>
                      ))}
                      <th scope="col">Match status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {result.comparison.fields.map((field) => (
                      <tr key={field.field}>
                        <td>{field.field}</td>
                        <td>{String(field.merged_value ?? "-")}</td>
                        {sourcesForComparison.map((source) => (
                          <td key={`${field.field}-${source}`}>{comparisonBySource(field, source)}</td>
                        ))}
                        <td><Badge label={field.status} tone={comparisonTone(field.status)} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </details>
          </>
        )}
        {activeTab === "Full Text" && (
          <div className="citation-layout">
            <div className="citation-summary-grid">
              <article className="mini-card">
                <h4>Full Text Summary</h4>
                <MetadataRow label="Any candidate found" value={result.full_text.summary.has_any_full_text_candidate ? "Yes" : "No"} />
                <MetadataRow label="Candidates" value={result.full_text.summary.candidate_count} />
                <MetadataRow label="Open" value={result.full_text.summary.open_candidate_count} />
                <MetadataRow label="Likely open" value={result.full_text.summary.likely_open_candidate_count} />
                <MetadataRow label="Restricted" value={result.full_text.summary.restricted_candidate_count} />
                <MetadataRow label="Sources with candidates" value={result.full_text.summary.sources_with_candidates.join(", ") || "None"} />
              </article>
              <article className="mini-card">
                <h4>Best Candidate</h4>
                {result.full_text.summary.best_candidate ? (
                  <div>
                    <p><strong>{result.full_text.summary.best_candidate.label ?? "Best full text candidate"}</strong></p>
                    <p className="helper-text">{result.full_text.summary.best_candidate.source}</p>
                    <div className="badge-row">
                      <Badge label={result.full_text.summary.best_candidate.access_status} tone={fullTextAccessTone(result.full_text.summary.best_candidate.access_status)} />
                      <Badge label={result.full_text.summary.best_candidate.link_type} />
                      {result.full_text.summary.best_candidate.format ? <Badge label={result.full_text.summary.best_candidate.format} /> : null}
                      {result.full_text.summary.best_candidate.license ? <Badge label={result.full_text.summary.best_candidate.license} /> : null}
                    </div>
                    <p>
                      <a href={result.full_text.summary.best_candidate.url} target="_blank" rel="noreferrer">
                        Open best full text candidate
                      </a>
                    </p>
                  </div>
                ) : (
                  <p className="helper-text">No full text candidate found.</p>
                )}
              </article>
            </div>
            <article className="mini-card">
              <h4>All Candidates</h4>
              {result.full_text.candidates.length === 0 ? (
                <p className="helper-text">No candidate full text locations returned by selected sources.</p>
              ) : (
                <ul className="list">
                  {result.full_text.candidates.map((candidate) => (
                    <li key={candidate.id} className="list-item">
                      <Badge label={candidate.source} />
                      <Badge label={candidate.access_status} tone={fullTextAccessTone(candidate.access_status)} />
                      <Badge label={candidate.link_type} />
                      {candidate.format ? <Badge label={candidate.format} /> : null}
                      {candidate.domain ? <Badge label={candidate.domain} /> : null}
                      {candidate.is_best_candidate ? <Badge label="best" tone="success" /> : null}
                      <a href={candidate.url} target="_blank" rel="noreferrer">{candidate.label ?? candidate.url}</a>
                    </li>
                  ))}
                </ul>
              )}
            </article>
            <article className="mini-card">
              <h4>Source Contributions</h4>
              {result.full_text.source_results.length === 0 ? (
                <p className="helper-text">No full text source contributions available.</p>
              ) : (
                <div className="sources-grid">
                  {result.full_text.source_results.map((sourceResult) => (
                    <article key={sourceResult.source} className="source-card">
                      <h4>{sourceResult.source}</h4>
                      <div className="badge-row">
                        <Badge label={sourceResult.success ? "success" : "failed"} tone={sourceResult.success ? "success" : "danger"} />
                        <Badge label={`${sourceResult.candidates.length} candidates`} />
                      </div>
                      {sourceResult.warnings.length > 0 ? (
                        <p className="helper-text">{sourceResult.warnings[0]}</p>
                      ) : null}
                    </article>
                  ))}
                </div>
              )}
            </article>
          </div>
        )}
        {activeTab === "Citations" && (
          <div className="citation-layout">
            <div className="citation-summary-grid">
              <article className="mini-card">
                <h4>Citation Summary</h4>
                <MetadataRow label="References" value={result.citation_summary.total_references} />
                <MetadataRow label="Citations" value={result.citation_summary.total_citations} />
                <MetadataRow label="Metric references" value={result.citation_metrics.reference_count} />
                <MetadataRow label="Metric citations" value={result.citation_metrics.citation_count} />
              </article>
              <article className="mini-card">
                <h4>Citation Sources</h4>
                <p>
                  <strong>Selected:</strong> {result.selected_citation_sources.join(", ") || "None"}
                </p>
                <p>
                  <strong>With data:</strong> {result.citation_summary.citation_sources_with_data.join(", ") || "None"}
                </p>
                {result.citation_sources.length > 0 ? (
                  <div className="badge-row">
                    {result.citation_sources.map((source) => (
                      <Badge key={source.source} label={`${source.source}: ${source.reference_count} refs / ${source.citation_count} cits`} />
                    ))}
                  </div>
                ) : (
                  <p className="helper-text">No citation source execution details available.</p>
                )}
              </article>
            </div>

            <article className="mini-card">
              <h4>References</h4>
              {result.references.length === 0 ? (
                <p className="helper-text">No outgoing references returned by selected citation sources.</p>
              ) : (
                <ul className="list">
                  {result.references.map((reference, idx) => (
                    <li key={`${reference.source}-${reference.doi ?? reference.title ?? idx}`} className="list-item">
                      <Badge label={reference.source} />
                      {reference.url ? (
                        <a href={reference.url} target="_blank" rel="noreferrer">
                          {reference.doi ?? reference.title ?? "Reference"}
                        </a>
                      ) : (
                        <span>{reference.doi ?? reference.title ?? "Reference"}</span>
                      )}
                      {reference.title ? <span className="helper-text">{reference.title}</span> : null}
                    </li>
                  ))}
                </ul>
              )}
            </article>

            <article className="mini-card">
              <h4>Citations</h4>
              {result.citations.length === 0 ? (
                <p className="helper-text">No incoming citations returned by selected citation sources.</p>
              ) : (
                <ul className="list">
                  {result.citations.map((citation, idx) => (
                    <li key={`${citation.source}-${citation.doi ?? citation.title ?? idx}`} className="list-item">
                      <Badge label={citation.source} />
                      {citation.url ? (
                        <a href={citation.url} target="_blank" rel="noreferrer">
                          {citation.doi ?? citation.title ?? "Citation"}
                        </a>
                      ) : (
                        <span>{citation.doi ?? citation.title ?? "Citation"}</span>
                      )}
                      {citation.title ? <span className="helper-text">{citation.title}</span> : null}
                    </li>
                  ))}
                </ul>
              )}
            </article>
          </div>
        )}
        {activeTab === "Pure Update" && (
          <div className="citation-layout">
            <article className="mini-card">
              <h4>Pure Enrichment Workspace</h4>
              <p className="helper-text">
                Use this dedicated workspace to select safe additions and preview the update plan before sending changes to Pure.
              </p>
            </article>
            <PureEnrichmentPanel result={result} />
          </div>
        )}
        {activeTab === "Sources" && (
          <div className="sources-grid">
            {result.source_results.map((source) => (
              <article key={source.source} className="source-card">
                <h4>{source.source}</h4>
                <div className="badge-row">
                  <Badge label={source.source_category ?? "unknown"} />
                  <Badge label={result.requested_sources.includes(source.source) ? "selected" : "not selected"} />
                  {result.selected_comparison_sources.includes(source.source) ? <Badge label="metadata" /> : null}
                  {result.selected_enrichment_sources.includes(source.source) ? <Badge label="enrichment" /> : null}
                  {result.selected_citation_sources.includes(source.source) ? <Badge label="citation" /> : null}
                  {result.selected_fulltext_sources.includes(source.source) ? <Badge label="fulltext" /> : null}
                </div>
                {(() => {
                  const status = sourceStatusLabel(source.status);
                  return <Badge label={status} tone={status === "success" ? "success" : status === "failed" ? "danger" : "neutral"} />;
                })()}
                <p>
                  <strong>Fields found:</strong> {countSourceFields(source)}
                </p>
                <Badge
                  label={sourceHighlights(source).join(" • ") || "No key highlights"}
                  tone="neutral"
                />
                {source.full_text_candidates.length > 0 ? (
                  <p className="helper-text">Full text candidates: {source.full_text_candidates.length}</p>
                ) : null}
                {source.error ? <p className="error-text">{source.error}</p> : null}
                {source.error_type ? <p className="helper-text">Type: {source.error_type}</p> : null}
                {source.status !== "success" ? (
                  <p className={sourceUiStatus(source) === "failed" ? "error-text" : "helper-text"}>
                    {source.warnings[0] ?? source.error ?? "No additional details."}
                  </p>
                ) : null}
                {source.publication ? (
                  <details>
                    <summary>Normalized metadata</summary>
                    <div className="source-meta-list">
                      <MetadataRow label="Title" value={source.publication.title} />
                      <MetadataRow label="Journal" value={source.publication.journal} />
                      <MetadataRow label="Publisher" value={source.publication.publisher} />
                      <MetadataRow label="Year" value={source.publication.published_year} />
                      <MetadataRow label="Type" value={source.publication.publication_type} />
                      <MetadataRow label="OA status" value={source.publication.open_access_status} />
                      <MetadataRow label="License" value={source.publication.license} />
                    </div>
                  </details>
                ) : null}
                {source.raw ? (
                  <details>
                    <summary>Raw JSON</summary>
                    <pre className="raw-json">{JSON.stringify(source.raw, null, 2)}</pre>
                  </details>
                ) : null}
              </article>
            ))}
          </div>
        )}
      </div>
    </section>
  );
}

function IdentifierGroup({ title, items }: { title: string; items: ResolveResponse["identifiers"] }) {
  return (
    <section>
      <h4>{title}</h4>
      <ul className="list">
        {items.map((identifier, index) => (
          <li key={`${identifier.type}-${identifier.value}-${index}`} className="list-item">
            <Badge label={identifier.type.toUpperCase()} />
            {identifier.url ? (
              <a href={identifier.url} target="_blank" rel="noreferrer">
                {identifier.value}
              </a>
            ) : (
              <span>{identifier.value}</span>
            )}
          </li>
        ))}
        {items.length === 0 && <p>No identifiers in this group.</p>}
      </ul>
    </section>
  );
}

function MetadataRow({ label, value }: { label: string; value: string | number | null | undefined }) {
  return (
    <p>
      <strong>{label}:</strong> {value === undefined || value === null || String(value).trim() === "" ? "Unknown" : String(value)}
    </p>
  );
}

function TagList({ label, values }: { label: string; values: string[] }) {
  return (
    <div>
      <p>
        <strong>{label}:</strong>
      </p>
      {values.length > 0 ? (
        <div className="badge-row">
          {values.map((value) => (
            <Badge key={value} label={value} />
          ))}
        </div>
      ) : (
        <p className="helper-text">No {label.toLowerCase()} found.</p>
      )}
    </div>
  );
}

function RelatedIdentifierList({ items }: { items: RelatedIdentifier[] | undefined }) {
  if (!items || items.length === 0) {
    return <p className="helper-text">No related identifiers found.</p>;
  }

  return (
    <div>
      <p>
        <strong>Related identifiers:</strong>
      </p>
      <ul className="inline-list">
        {items.map((item, idx) => (
          <li key={`${item.relation_type}-${item.identifier_type}-${item.value}-${idx}`}>
            {item.relation_type} • {item.identifier_type}:{" "}
            {item.url ? (
              <a href={item.url} target="_blank" rel="noreferrer">
                {item.value}
              </a>
            ) : (
              item.value
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
