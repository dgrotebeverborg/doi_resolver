import { useMemo, useState } from "react";

import type { ComparisonField, ResolveResponse } from "../types/api";
import { Badge } from "./Badge";

type Props = {
  result: ResolveResponse;
  sourcesForComparison: string[];
};

type FilterMode = "all" | "conflict" | "close_match" | "missing" | "exact_match";

export function ComparisonStudio({ result, sourcesForComparison }: Props) {
  const [filter, setFilter] = useState<FilterMode>("conflict");
  const [query, setQuery] = useState("");
  const [visibleSources, setVisibleSources] = useState<Set<string>>(new Set(sourcesForComparison));

  const counts = useMemo(() => {
    const base = { conflict: 0, close_match: 0, missing: 0, exact_match: 0 };
    for (const field of result.comparison.fields) {
      if (field.status in base) {
        base[field.status as keyof typeof base] += 1;
      }
    }
    return base;
  }, [result.comparison.fields]);

  const filteredFields = useMemo(() => {
    const normalizedQuery = query.trim().toLowerCase();
    const rows = result.comparison.fields.filter((field) => {
      if (filter !== "all" && field.status !== filter) return false;
      if (!normalizedQuery) return true;
      return field.field.toLowerCase().includes(normalizedQuery);
    });

    const priority = { conflict: 0, close_match: 1, missing: 2, exact_match: 3 };
    return rows.sort((a, b) => {
      const pa = priority[a.status as keyof typeof priority] ?? 99;
      const pb = priority[b.status as keyof typeof priority] ?? 99;
      if (pa !== pb) return pa - pb;
      return a.field.localeCompare(b.field);
    });
  }, [filter, query, result.comparison.fields]);

  return (
    <div className="comparison-studio">
      <div className="comparison-topbar">
        <div className="badge-row">
          <Badge label={`${counts.conflict} conflicts`} tone={counts.conflict > 0 ? "danger" : "neutral"} />
          <Badge label={`${counts.close_match} close`} tone={counts.close_match > 0 ? "warning" : "neutral"} />
          <Badge label={`${counts.missing} missing`} tone={counts.missing > 0 ? "warning" : "neutral"} />
          <Badge label={`${counts.exact_match} exact`} tone="success" />
        </div>
        <input
          className="input comparison-search"
          placeholder="Filter fields (e.g. title, journal)"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
        />
      </div>

      <div className="comparison-toolbar">
        <div className="badge-row">
          <FilterChip active={filter === "conflict"} label="Conflicts" onClick={() => setFilter("conflict")} />
          <FilterChip active={filter === "close_match"} label="Close" onClick={() => setFilter("close_match")} />
          <FilterChip active={filter === "missing"} label="Missing" onClick={() => setFilter("missing")} />
          <FilterChip active={filter === "exact_match"} label="Exact" onClick={() => setFilter("exact_match")} />
          <FilterChip active={filter === "all"} label="All fields" onClick={() => setFilter("all")} />
        </div>
        <div className="badge-row">
          <Badge label="Visible sources:" />
          {sourcesForComparison.map((source) => (
            <button
              key={source}
              type="button"
              className={`source-chip ${visibleSources.has(source) ? "source-chip-on" : ""}`}
              onClick={() => {
                setVisibleSources((current) => {
                  const next = new Set(current);
                  if (next.has(source)) next.delete(source);
                  else next.add(source);
                  return next;
                });
              }}
            >
              {source}
            </button>
          ))}
        </div>
      </div>

      <div className="comparison-card-grid">
        {filteredFields.map((field) => (
          <ComparisonFieldCard key={field.field} field={field} visibleSources={visibleSources} />
        ))}
      </div>
      {filteredFields.length === 0 ? <p className="helper-text">No fields match the current filter.</p> : null}
    </div>
  );
}

function ComparisonFieldCard({ field, visibleSources }: { field: ComparisonField; visibleSources: Set<string> }) {
  const visibleRows = Object.entries(field.values_by_source).filter(([source]) => visibleSources.has(source));
  const mergedText = normalizeDisplay(field.merged_value);
  return (
    <article className={`mini-card comparison-field-card comparison-${field.status}`}>
      <div className="comparison-field-head">
        <h4>{field.field}</h4>
        <Badge
          label={field.status.replace("_", " ")}
          tone={field.status === "conflict" ? "danger" : field.status === "exact_match" ? "success" : "warning"}
        />
      </div>
      <p className="comparison-merged-value">
        <strong>Merged:</strong> {mergedText}
      </p>
      <div className="comparison-source-rows">
        {visibleRows.map(([source, value]) => (
          <div key={source} className="comparison-source-row">
            <Badge label={source} />
            <span>{renderComparedValue(mergedText, normalizeDisplay(value))}</span>
          </div>
        ))}
      </div>
      <p className="helper-text">{explainMerge(field)}</p>
    </article>
  );
}

function FilterChip({ active, label, onClick }: { active: boolean; label: string; onClick: () => void }) {
  return (
    <button type="button" className={`text-button ${active ? "tab-active" : ""}`} onClick={onClick}>
      {label}
    </button>
  );
}

function explainMerge(field: ComparisonField): string {
  if (field.status === "exact_match") return "All visible sources agree on this field.";
  if (field.status === "missing") return "No selected comparison source returned a value.";
  if (field.status === "close_match") return "Sources are similar; merged value selected with normalization + priority.";
  const winnerSources = Object.entries(field.values_by_source)
    .filter(([, value]) => normalizeDisplay(value) === normalizeDisplay(field.merged_value))
    .map(([source]) => source);
  return winnerSources.length > 0
    ? `Conflict detected. Merged value aligns with: ${winnerSources.join(", ")}.`
    : "Conflict detected. Merged value selected by resolver rules.";
}

function renderComparedValue(merged: string, candidate: string): string {
  if (candidate === "-") return "-";
  if (merged === "-" || merged === candidate) return candidate;
  return candidate;
}

function normalizeDisplay(value: string | number | boolean | null | undefined): string {
  if (value === null || value === undefined || String(value).trim() === "") return "-";
  return String(value);
}
