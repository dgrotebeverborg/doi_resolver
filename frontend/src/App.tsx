import { useState } from "react";
import { ResolverPanel } from "./components/ResolverPanel";
import { ResultsTabs } from "./components/ResultsTabs";
import { SummaryCard } from "./components/SummaryCard";
import { MappingView } from "./components/MappingView";
import { useDoiResolver } from "./features/doi-resolver/useDoiResolver";
import { Badge } from "./components/Badge";
import { hasConflicts, sourceStatusCounts, sourceUiStatus, sourceUiTone } from "./features/doi-resolver/viewModel";

export function App() {
  const [mappingOpen, setMappingOpen] = useState(false);
  const { loading, error, result, submit, sources, selectedSources, setSelectedSources, sourcesLoading, apiStatus } = useDoiResolver();
  const showConflictWarning = !!result && hasConflicts(result);
  const hasWarnings = !!result && (result.warnings.length > 0 || result.errors.length > 0);
  const statusCounts = result ? sourceStatusCounts(result) : null;

  return (
    <main className="layout">
      <header className="header">
        <div className="header-top">
          <h1>DOI Resolver</h1>
          <button type="button" className="button button-secondary mapping-launch" onClick={() => setMappingOpen(true)}>
            Mapping
          </button>
        </div>
        <p>Resolve and compare publication metadata across scholarly sources.</p>
        <p className="helper-text">
          Enter a DOI to retrieve metadata, authors, organizations, identifiers, and provenance across multiple sources.
        </p>
      </header>

      <ResolverPanel
        loading={loading}
        sourcesLoading={sourcesLoading}
        sources={sources}
        selectedSources={selectedSources}
        onSelectedSourcesChange={setSelectedSources}
        onSubmit={submit}
      />

      {error ? <section className="card error-text">Error: {error}</section> : null}
      {result ? (
        <div className="results-stack">
          <div className="summary-status-grid">
            <SummaryCard
              result={result}
              onExport={() => {
                const blob = new Blob([JSON.stringify(result, null, 2)], { type: "application/json" });
                const url = URL.createObjectURL(blob);
                const anchor = document.createElement("a");
                anchor.href = url;
                anchor.download = `doi-resolver-${result.normalized_doi.replace(/[^\w.-]+/g, "_")}.json`;
                anchor.click();
                URL.revokeObjectURL(url);
              }}
            />
            {hasWarnings || showConflictWarning ? (
              <section className="card warning-panel">
                <h3>Resolution Status</h3>
                {showConflictWarning ? <Badge label="Conflicts detected in comparison fields" tone="danger" /> : null}
                {statusCounts ? (
                  <div className="badge-row">
                    <Badge label={`${statusCounts.found} found`} tone="success" />
                    <Badge label={`${statusCounts.not_found} not found`} tone="neutral" />
                    <Badge label={`${statusCounts.skipped} skipped`} tone="neutral" />
                    <Badge label={`${statusCounts.failed} failed`} tone={statusCounts.failed > 0 ? "danger" : "neutral"} />
                  </div>
                ) : null}
                <div className="source-status-row">
                  {result.source_results.map((source) => (
                    <Badge key={source.source} label={`${source.source}: ${sourceUiStatus(source).replace("_", " ")}`} tone={sourceUiTone(source)} />
                  ))}
                </div>
                <p className="helper-text">Open the Sources tab for detailed per-source diagnostics.</p>
              </section>
            ) : null}
          </div>
          <ResultsTabs result={result} />
        </div>
      ) : (
        <section className="card">
          <h3>Ready to Resolve</h3>
          <p>Provide a DOI above to see merged metadata, source comparisons, and provenance details.</p>
        </section>
      )}
      {mappingOpen ? <MappingView sources={sources} result={result} onClose={() => setMappingOpen(false)} /> : null}
      <footer className="status-footer">
        <span>Backend API:</span>
        <Badge
          label={apiStatus === "up" ? "online" : apiStatus === "down" ? "offline" : "checking"}
          tone={apiStatus === "up" ? "success" : apiStatus === "down" ? "danger" : "neutral"}
        />
      </footer>
    </main>
  );
}
