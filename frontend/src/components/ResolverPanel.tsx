import { FormEvent, useEffect, useMemo, useState } from "react";

import {
  allSelectedSources,
  coreOnlySelectedSources,
  defaultSelectedSources,
  metadataOnlySelectedSources,
  sourceIdsByCategory,
} from "../features/doi-resolver/sourceConfig";
import type { SourceDefinition } from "../types/api";
import { Badge } from "./Badge";

type Props = {
  loading: boolean;
  sourcesLoading: boolean;
  sources: SourceDefinition[];
  selectedSources: string[];
  onSelectedSourcesChange: (selected: string[]) => void;
  onSubmit: (doi: string, selectedSources: string[]) => void;
};

const DOI_PATTERN = /10\.\d{4,9}\/\S+/i;

export function ResolverPanel({
  loading,
  sourcesLoading,
  sources,
  selectedSources,
  onSelectedSourcesChange,
  onSubmit,
}: Props) {
  const [doi, setDoi] = useState("");
  const [touched, setTouched] = useState(false);
  const [showDetails, setShowDetails] = useState(false);

  const normalizedInput = doi
    .trim()
    .replace(/^https?:\/\/(dx\.)?doi\.org\//i, "")
    .replace(/^doi:\s*/i, "");
  const isValidDoi = DOI_PATTERN.test(normalizedInput);
  const comparisonSources = useMemo(() => sources.filter((source) => source.category === "comparison"), [sources]);
  const enrichmentSources = useMemo(() => sources.filter((source) => source.category === "enrichment"), [sources]);
  const citationSources = useMemo(() => sources.filter((source) => source.category === "citation"), [sources]);
  const fulltextSources = useMemo(() => sources.filter((source) => source.category === "fulltext"), [sources]);
  const fulltextCapabilitySources = useMemo(() => sources.filter((source) => source.visible_in_fulltext), [sources]);

  useEffect(() => {
    if (!sourcesLoading && sources.length > 0 && selectedSources.length === 0) {
      setShowDetails(true);
    }
  }, [sourcesLoading, sources.length, selectedSources.length]);

  function toggleSource(sourceId: string) {
    if (selectedSources.includes(sourceId)) {
      onSelectedSourcesChange(selectedSources.filter((id) => id !== sourceId));
      return;
    }
    onSelectedSourcesChange([...selectedSources, sourceId]);
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setTouched(true);
    if (!isValidDoi || selectedSources.length === 0) return;
    onSubmit(doi, selectedSources);
  }

  return (
    <form className="card resolver-panel" onSubmit={handleSubmit}>
      <div className="resolver-head">
        <label htmlFor="doi-input" className="label">
          DOI
        </label>
        <p className="helper-text">Select sources first. Comparison drives metadata table columns, enrichment augments entities, citation sources power network views, and full text sources provide candidate full text locations.</p>
      </div>
      <div className="row">
        <input
          id="doi-input"
          className="input"
          value={doi}
          onChange={(event) => setDoi(event.target.value)}
          onBlur={() => setTouched(true)}
          placeholder="10.1038/s41586-020-2649-2"
          required
        />
        <button type="submit" className="button" disabled={loading || !isValidDoi || selectedSources.length === 0 || sourcesLoading}>
          {loading ? (
            <span className="button-content">
              <span className="spinner" />
              Resolving...
            </span>
          ) : (
            "Resolve"
          )}
        </button>
      </div>
      {touched && !isValidDoi ? <p className="error-text">Please enter a valid DOI.</p> : null}
      <button
        type="button"
        className="text-button details-toggle"
        onClick={() => setShowDetails((current) => !current)}
        aria-expanded={showDetails}
      >
        {showDetails ? "Hide details" : "Details"}
      </button>
      {!sourcesLoading && sources.length > 0 && selectedSources.length === 0 ? <p className="error-text">Select at least one source in Details.</p> : null}

      {showDetails ? (
        <>
          <p className="helper-text">Supports DOI and DOI URL.</p>
          <div className="source-actions">
            <button type="button" className="text-button" onClick={() => onSelectedSourcesChange(allSelectedSources(sources))}>
              All on
            </button>
            <button type="button" className="text-button" onClick={() => onSelectedSourcesChange(coreOnlySelectedSources(sources))}>
              Core only
            </button>
            <button type="button" className="text-button" onClick={() => onSelectedSourcesChange(metadataOnlySelectedSources(sources))}>
              Metadata only
            </button>
            <button type="button" className="text-button" onClick={() => onSelectedSourcesChange(defaultSelectedSources(sources))}>
              Reset defaults
            </button>
          </div>

          <section>
            <div className="section-head">
              <h3>Comparison Sources</h3>
              <Badge label={`${sourceIdsByCategory(sources, "comparison").length} available`} />
            </div>
            <div className="source-grid">
              {comparisonSources.map((source) => (
                <SourceToggleCard
                  key={source.id}
                  source={source}
                  checked={selectedSources.includes(source.id)}
                  onToggle={() => toggleSource(source.id)}
                />
              ))}
            </div>
          </section>

          <section>
            <div className="section-head">
              <h3>Enrichment Sources</h3>
              <Badge label={`${sourceIdsByCategory(sources, "enrichment").length} available`} />
            </div>
            <div className="source-grid">
              {enrichmentSources.map((source) => (
                <SourceToggleCard
                  key={source.id}
                  source={source}
                  checked={selectedSources.includes(source.id)}
                  onToggle={() => toggleSource(source.id)}
                />
              ))}
            </div>
          </section>

          <section>
            <div className="section-head">
              <h3>Citation / Network Sources</h3>
              <Badge label={`${sourceIdsByCategory(sources, "citation").length} available`} />
            </div>
            <div className="source-grid">
              {citationSources.map((source) => (
                <SourceToggleCard
                  key={source.id}
                  source={source}
                  checked={selectedSources.includes(source.id)}
                  onToggle={() => toggleSource(source.id)}
                />
              ))}
            </div>
          </section>

          <section>
            <div className="section-head">
              <h3>Full Text Sources</h3>
              <Badge label={`${sourceIdsByCategory(sources, "fulltext").length} configurable`} />
            </div>
            <div className="source-grid">
              {fulltextSources.map((source) => (
                <SourceToggleCard
                  key={source.id}
                  source={source}
                  checked={selectedSources.includes(source.id)}
                  onToggle={() => toggleSource(source.id)}
                />
              ))}
            </div>
            <p className="helper-text">Full text discovery capabilities from already-selected metadata sources are shown below and do not require duplicate toggles.</p>
            <div className="source-grid">
              {fulltextCapabilitySources.map((source) => (
                <SourceCapabilityChip key={`fulltext-cap-${source.id}`} source={source} enabled={selectedSources.includes(source.id)} />
              ))}
            </div>
          </section>
        </>
      ) : null}
    </form>
  );
}

function SourceToggleCard({
  source,
  checked,
  onToggle,
}: {
  source: SourceDefinition;
  checked: boolean;
  onToggle: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onToggle}
      className={`source-chip ${checked ? "source-chip-on" : ""}`}
      aria-pressed={checked}
      title={`${source.label} — ${source.description}`}
    >
      <span className="source-chip-dot" />
      {source.label}
    </button>
  );
}

function SourceCapabilityChip({ source, enabled }: { source: SourceDefinition; enabled: boolean }) {
  return (
    <span className={`source-chip ${enabled ? "source-chip-on" : ""}`} title={`${source.label} — full text capability`}>
      <span className="source-chip-dot" />
      {source.label}
    </span>
  );
}
