import type { ResolveResponse } from "../types/api";
import { Badge } from "./Badge";
import { countSuccessfulSources } from "../features/doi-resolver/viewModel";

type Props = {
  result: ResolveResponse;
  onExport: () => void;
};

export function SummaryCard({ result, onExport }: Props) {
  const publication = result.publication;
  const successCount = countSuccessfulSources(result);
  const sourceCount = result.source_results.length;
  const doiHref = `https://doi.org/${result.normalized_doi}`;
  const publisher = publication?.publisher ?? "Unknown";
  const oaStatus = publication?.open_access_status ?? "Unknown";

  return (
    <section className="card">
      <div className="summary-head">
        <h3>Summary</h3>
        <button type="button" className="text-button" onClick={onExport}>
          Export JSON
        </button>
      </div>
      <p>
        <strong>DOI:</strong>{" "}
        <a href={doiHref} target="_blank" rel="noreferrer" className="doi-link">
          {result.normalized_doi}
        </a>
      </p>
      <p>
        <strong>Title:</strong> {publication?.title ?? "Unknown"}
      </p>
      <p>
        <strong>Journal:</strong> {publication?.journal ?? "Unknown"}
      </p>
      <p>
        <strong>Year:</strong> {publication?.published_year ?? "Unknown"}
      </p>
      <p>
        <strong>Publisher:</strong> {publisher}
      </p>
      <p>
        <strong>OA Status:</strong> {oaStatus}
      </p>
      <p>
        <strong>Record status:</strong> {publication?.record_status ?? "Unknown"}
      </p>
      <p>
        <strong>Retracted:</strong> {publication?.is_retracted === undefined || publication?.is_retracted === null ? "Unknown" : publication.is_retracted ? "Yes" : "No"}
      </p>
      {publication?.open_access_url ? (
        <p>
          <strong>OA URL:</strong>{" "}
          <a href={publication.open_access_url} target="_blank" rel="noreferrer" className="doi-link">
            Open link
          </a>
        </p>
      ) : null}
      <div className="badge-row">
        <Badge label={`${result.authors.length} Persons`} />
        <Badge label={`${result.organizations.length} Organizations`} />
        <Badge label={`${result.identifiers.length} Identifiers`} />
        <Badge label={`${result.full_text.summary.candidate_count} Full Text`} />
        <Badge label={`${result.citation_summary.total_references} References`} />
        <Badge label={`${result.citation_summary.total_citations} Citations`} />
        <Badge label={`${successCount}/${sourceCount} Sources`} tone={successCount > 0 ? "success" : "danger"} />
      </div>
    </section>
  );
}
