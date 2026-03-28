import { useMemo, useState } from "react";
import type { ResolveResponse, SourceDefinition } from "../types/api";
import { MAPPING_FIELDS, sourceLabel } from "../features/doi-resolver/mappingArchitecture";
import { Badge } from "./Badge";

type Props = {
  sources: SourceDefinition[];
  result: ResolveResponse | null;
  onClose: () => void;
};

export function MappingView({ sources, result, onClose }: Props) {
  const [enabledSources, setEnabledSources] = useState<Set<string>>(new Set(sources.map((source) => source.id)));
  const [onlyUpdatable, setOnlyUpdatable] = useState(false);
  const [activeFieldId, setActiveFieldId] = useState<string>(MAPPING_FIELDS[0]?.id ?? "");

  const visibleFields = useMemo(
    () =>
      MAPPING_FIELDS.filter((field) => {
        if (onlyUpdatable && !field.pureTarget) return false;
        return field.sourceIds.some((sourceId) => enabledSources.has(sourceId));
      }),
    [enabledSources, onlyUpdatable],
  );

  const activeField = visibleFields.find((field) => field.id === activeFieldId) ?? visibleFields[0] ?? null;
  const activeStatus = result?.comparison.fields.find((field) => field.field === activeField?.id)?.status ?? null;

  const sourceUsage = useMemo(() => {
    const usage = new Map<string, number>();
    for (const field of visibleFields) {
      for (const sourceId of field.sourceIds) {
        usage.set(sourceId, (usage.get(sourceId) ?? 0) + 1);
      }
    }
    return usage;
  }, [visibleFields]);

  function toggleSource(sourceId: string) {
    setEnabledSources((current) => {
      const next = new Set(current);
      if (next.has(sourceId)) next.delete(sourceId);
      else next.add(sourceId);
      return next;
    });
  }

  return (
    <section className="mapping-page">
      <div className="mapping-topbar">
        <div>
          <h2>Mapping Studio</h2>
          <p className="helper-text">Interactive architecture view: source routes {"->"} normalized fields {"->"} PURE update paths.</p>
        </div>
        <button type="button" className="button" onClick={onClose}>
          Close
        </button>
      </div>

      <section className="mapping-control-panel">
        <div className="mapping-actions">
          <button type="button" className="text-button" onClick={() => setEnabledSources(new Set(sources.map((source) => source.id)))}>
            All sources
          </button>
          <button type="button" className="text-button" onClick={() => setEnabledSources(new Set())}>
            None
          </button>
          <button type="button" className={`text-button ${onlyUpdatable ? "text-button-active" : ""}`} onClick={() => setOnlyUpdatable((value) => !value)}>
            PURE-updatable only
          </button>
        </div>
        <div className="mapping-source-filter">
          {sources.map((source) => (
            <button
              key={source.id}
              type="button"
              className={`mapping-filter-chip ${enabledSources.has(source.id) ? "mapping-filter-chip-on" : ""}`}
              onClick={() => toggleSource(source.id)}
            >
              <span>{source.label}</span>
              <small>{sourceUsage.get(source.id) ?? 0}</small>
            </button>
          ))}
        </div>
      </section>

      <div className="mapping-workspace">
        <section className="mapping-canvas">
          {visibleFields.map((field) => (
            <article
              key={field.id}
              className={`mapping-flow-card ${activeField?.id === field.id ? "mapping-flow-card-active" : ""}`}
              onClick={() => setActiveFieldId(field.id)}
            >
              <header>
                <h4>{field.label}</h4>
                <Badge label={field.pureTarget ? "PURE target" : "No PURE target"} tone={field.pureTarget ? "success" : "neutral"} />
              </header>
              <p className="mapping-path">{field.normalizedPath}</p>
              <div className="mapping-connector-row">
                {field.sourceIds.map((sourceId) => (
                  <span key={`${field.id}-${sourceId}`} className={`mapping-node ${enabledSources.has(sourceId) ? "mapping-node-on" : ""}`}>
                    {sourceLabel(sourceId, sources)}
                  </span>
                ))}
              </div>
            </article>
          ))}
        </section>

        <aside className="mapping-inspector">
          {activeField ? (
            <>
              <h3>{activeField.label}</h3>
              <div className="mapping-trace">
                <div className="mapping-trace-box">
                  <h5>Source Inputs</h5>
                  <div className="mapping-trace-badges">
                    {activeField.sourceIds.map((sourceId) => (
                      <Badge key={`trace-${sourceId}`} label={sourceLabel(sourceId, sources)} tone={enabledSources.has(sourceId) ? "success" : "neutral"} />
                    ))}
                  </div>
                </div>
                <div className="mapping-trace-arrow">→</div>
                <div className="mapping-trace-box">
                  <h5>Normalized Field</h5>
                  <code>{activeField.normalizedPath}</code>
                </div>
                <div className="mapping-trace-arrow">→</div>
                <div className="mapping-trace-box">
                  <h5>PURE Target</h5>
                  <code>{activeField.pureTarget ?? "No direct PURE update mapping"}</code>
                </div>
              </div>

              <div className="mapping-status-row">
                <Badge label={`field id: ${activeField.id}`} />
                {activeStatus ? <Badge label={`current comparison status: ${activeStatus}`} tone={activeStatus === "conflict" ? "danger" : activeStatus === "exact_match" ? "success" : "warning"} /> : null}
                {result ? <Badge label={`DOI: ${result.normalized_doi}`} /> : null}
              </div>
            </>
          ) : (
            <p className="helper-text">No fields visible with current source filter.</p>
          )}
        </aside>
      </div>
    </section>
  );
}
