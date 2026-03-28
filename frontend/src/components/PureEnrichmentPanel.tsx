import { useEffect, useMemo, useState } from "react";

import {
  buildPdfAttachSuggestions,
  buildPureEnrichmentSuggestions,
  buildSelectedPureEnrichmentPayload,
} from "../features/doi-resolver/pureEnrichment";
import { applyPureEnrichment, attachPurePdf, previewPureEnrichment } from "../services/api";
import type {
  PureAttachPdfResponse,
  PureEnrichmentDryRunResponse,
  PureEnrichmentUpdateResponse,
  ResolveResponse,
} from "../types/api";
import { Badge } from "./Badge";

type Props = {
  result: ResolveResponse;
};

type CandidateItem = {
  id: string;
  label: string;
  section: "Publication" | "Identifiers" | "Persons" | "Organizations";
  sources: string[];
  autoSelectable: boolean;
};

export function PureEnrichmentPanel({ result }: Props) {
  const suggestions = useMemo(() => buildPureEnrichmentSuggestions(result), [result]);
  const autoSelectedIds = useMemo(
    () => [
      ...suggestions.publication.filter((item) => item.autoSelectable).map((item) => item.id),
      ...suggestions.persons.filter((item) => item.autoSelectable).map((item) => item.id),
      ...suggestions.organizations.filter((item) => item.autoSelectable).map((item) => item.id),
    ],
    [suggestions],
  );
  const [selected, setSelected] = useState<Set<string>>(new Set(autoSelectedIds));
  const [appliedIds, setAppliedIds] = useState<Set<string>>(new Set());
  const [dryRun, setDryRun] = useState<PureEnrichmentDryRunResponse | null>(null);
  const [updateResult, setUpdateResult] = useState<PureEnrichmentUpdateResponse | null>(null);
  const [attachResult, setAttachResult] = useState<PureAttachPdfResponse | null>(null);
  const [includeRiskyPdfCandidates, setIncludeRiskyPdfCandidates] = useState(false);
  const [busyMode, setBusyMode] = useState<"idle" | "preview" | "update" | "attach_pdf">("idle");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setSelected(new Set(autoSelectedIds));
    setAppliedIds(new Set());
    setDryRun(null);
    setUpdateResult(null);
    setAttachResult(null);
    setIncludeRiskyPdfCandidates(false);
    setError(null);
  }, [autoSelectedIds]);

  const candidates = useMemo<CandidateItem[]>(
    () => [
      ...suggestions.publication.map((item) => ({
        id: item.id,
        label: `${humanizeField(item.field)}: ${truncateValue(item.value, 120)}`,
        section: "Publication" as const,
        sources: item.sources,
        autoSelectable: item.autoSelectable,
      })),
      ...suggestions.identifiers.map((item) => ({
        id: item.id,
        label: `${item.type}: ${truncateValue(item.value, 100)}`,
        section: "Identifiers" as const,
        sources: item.sources,
        autoSelectable: item.autoSelectable,
      })),
      ...suggestions.persons.map((item) => ({
        id: item.id,
        label: item.fullName,
        section: "Persons" as const,
        sources: item.sources,
        autoSelectable: item.autoSelectable,
      })),
      ...suggestions.organizations.map((item) => ({
        id: item.id,
        label: item.name,
        section: "Organizations" as const,
        sources: item.sources,
        autoSelectable: item.autoSelectable,
      })),
    ],
    [suggestions],
  );

  const visibleCandidates = candidates.filter((item) => !appliedIds.has(item.id));
  const leftItems = visibleCandidates.filter((item) => !selected.has(item.id));
  const rightItems = visibleCandidates.filter((item) => selected.has(item.id));
  const payload = useMemo(
    () => buildSelectedPureEnrichmentPayload(result, suggestions, selected),
    [result, selected, suggestions],
  );
  const pdfAttach = useMemo(() => buildPdfAttachSuggestions(suggestions), [suggestions]);
  const selectedFullTextCandidates = useMemo(
    () =>
      (includeRiskyPdfCandidates ? pdfAttach.candidates : pdfAttach.attachable).map((candidate) => ({
        url: candidate.url,
        source: candidate.source ?? null,
        label: candidate.label,
        link_type: candidate.linkType ?? null,
        format: candidate.format ?? null,
        access_status: candidate.accessStatus ?? null,
        license: candidate.license ?? null,
        sources: candidate.sources,
      })),
    [includeRiskyPdfCandidates, pdfAttach.attachable, pdfAttach.candidates],
  );
  const pureUuid = useMemo(() => {
    const pureSource = result.source_results.find((item) => item.source === "pure");
    if (!pureSource?.raw) return null;
    const raw = pureSource.raw as Record<string, unknown>;
    const items = Array.isArray(raw.items) ? raw.items : [];
    if (items.length === 0 || typeof items[0] !== "object" || !items[0]) return null;
    const first = items[0] as Record<string, unknown>;
    return typeof first.uuid === "string" ? first.uuid : null;
  }, [result.source_results]);

  const previewDisabled = busyMode !== "idle" || rightItems.length === 0;
  const updateDisabled = busyMode !== "idle" || rightItems.length === 0;
  const attachDisabled = busyMode !== "idle" || selectedFullTextCandidates.length === 0;
  const previewDisabledReason =
    busyMode !== "idle"
      ? "Another action is in progress."
      : rightItems.length === 0
        ? "Select at least one update candidate in the right column."
        : null;
  const attachDisabledReason =
    busyMode !== "idle"
      ? "Another action is in progress."
      : selectedFullTextCandidates.length === 0
        ? includeRiskyPdfCandidates
          ? "No PDF candidates are available."
          : "No direct PDF candidates available. Enable risky mode to try more links."
        : null;

  async function handlePreview() {
    setBusyMode("preview");
    setError(null);
    setUpdateResult(null);
    try {
      const response = await previewPureEnrichment(payload);
      setDryRun(response);
    } catch (cause) {
      setDryRun(null);
      setError(cause instanceof Error ? cause.message : "Preview failed");
    } finally {
      setBusyMode("idle");
    }
  }

  async function handleUpdate() {
    setBusyMode("update");
    setError(null);
    try {
      const response = await applyPureEnrichment({
        ...payload,
        pure_uuid: pureUuid ?? undefined,
        full_text_candidates: [],
      });
      setUpdateResult(response);
      setAttachResult(null);
      if (response.updated) {
        const updatedIds = new Set(selected);
        setAppliedIds((current) => new Set([...current, ...updatedIds]));
        setSelected((current) => {
          const next = new Set(current);
          for (const id of updatedIds) next.delete(id);
          return next;
        });
      }
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Update failed");
      setUpdateResult(null);
    } finally {
      setBusyMode("idle");
    }
  }

  async function handleAttachPdf() {
    setBusyMode("attach_pdf");
    setError(null);
    try {
      const response = await attachPurePdf({
        doi: result.normalized_doi,
        pure_uuid: pureUuid ?? undefined,
        full_text_candidates: selectedFullTextCandidates,
        include_weak_pdf_candidates: includeRiskyPdfCandidates,
      });
      setAttachResult(response);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "PDF attach failed");
      setAttachResult(null);
    } finally {
      setBusyMode("idle");
    }
  }

  if (!result.requested_sources.includes("pure")) {
    return (
      <section className="mini-card pure-enrichment-panel">
        <h4>Pure Update</h4>
        <p className="helper-text">Select `pure` as a source to generate update candidates.</p>
      </section>
    );
  }

  return (
    <section className="mini-card pure-enrichment-panel">
      <div className="pure-panel-head">
        <h4>Pure Update Candidates</h4>
        <div className="badge-row">
          <Badge label={`left: ${leftItems.length}`} />
          <Badge label={`right: ${rightItems.length}`} tone={rightItems.length > 0 ? "success" : "neutral"} />
          <Badge label={`${autoSelectedIds.length} auto-selected`} />
          {pureUuid ? <Badge label="record uuid found" tone="success" /> : <Badge label="uuid unresolved" tone="warning" />}
        </div>
      </div>
      <p className="helper-text">
        Left = not selected for update. Right = selected for update. Auto-selected items are supported by at least 2 sources.
      </p>

      <div className="pure-transfer-grid">
        <section className="pure-transfer-column">
          <h5>Not updating</h5>
          <div className="pure-candidate-list">
            {leftItems.length === 0 ? (
              <p className="helper-text">No remaining candidates.</p>
            ) : (
              leftItems.map((item) => (
                <button key={item.id} type="button" className="pure-candidate-chip" onClick={() => toggleSelected(item.id, setSelected)}>
                  <strong>{item.label}</strong>
                  <span className="helper-text">{item.section} • {item.sources.length} sources</span>
                </button>
              ))
            )}
          </div>
        </section>
        <section className="pure-transfer-column">
          <h5>Selected for update</h5>
          <div className="pure-candidate-list">
            {rightItems.length === 0 ? (
              <p className="helper-text">No selected candidates.</p>
            ) : (
              rightItems.map((item) => (
                <button key={item.id} type="button" className="pure-candidate-chip pure-candidate-chip-on" onClick={() => toggleSelected(item.id, setSelected)}>
                  <strong>{item.label}</strong>
                  <span className="helper-text">{item.section} • {item.sources.length} sources</span>
                </button>
              ))
            )}
          </div>
        </section>
      </div>

      <div className="pure-preview-actions">
        <button type="button" className="button" onClick={handlePreview} disabled={previewDisabled} title={previewDisabledReason ?? undefined}>
          {busyMode === "preview" ? "Previewing..." : "Preview plan"}
        </button>
        <button type="button" className="button" onClick={handleUpdate} disabled={updateDisabled} title={previewDisabledReason ?? undefined}>
          {busyMode === "update" ? "Updating..." : "Update Pure"}
        </button>
        <button
          type="button"
          className="button"
          onClick={handleAttachPdf}
          disabled={attachDisabled}
          title={attachDisabledReason ?? undefined}
        >
          {busyMode === "attach_pdf" ? "Attaching PDF..." : "Attach PDF to PURE"}
        </button>
      </div>
      {(previewDisabledReason || attachDisabledReason) ? (
        <p className="helper-text">
          {previewDisabledReason ?? attachDisabledReason}
        </p>
      ) : null}
      <div className="pure-pdf-status-row">
        <Badge label={`PDF candidates: ${pdfAttach.candidates.length}`} />
        <Badge label={`direct attachable: ${pdfAttach.attachable.length}`} tone={pdfAttach.attachable.length > 0 ? "success" : "warning"} />
        {pdfAttach.risky.length > 0 ? <Badge label={`risky candidates: ${pdfAttach.risky.length}`} tone="warning" /> : null}
        {includeRiskyPdfCandidates ? <Badge label="risky mode on" tone="warning" /> : null}
      </div>
      {pdfAttach.risky.length > 0 ? (
        <button
          type="button"
          className={`text-button ${includeRiskyPdfCandidates ? "text-button-active" : ""}`}
          onClick={() => setIncludeRiskyPdfCandidates((current) => !current)}
          disabled={busyMode !== "idle"}
        >
          {includeRiskyPdfCandidates ? "Use direct PDF candidates only" : "Include risky PDF candidates"}
        </button>
      ) : null}
      {pdfAttach.attachable.length === 0 && !includeRiskyPdfCandidates && pdfAttach.candidates.length > 0 ? (
        <p className="helper-text">
          No direct PDF candidates detected. You can enable risky mode to try landing-page style links.
        </p>
      ) : null}

      {error ? <p className="error-text">{error}</p> : null}

      {dryRun ? (
        <details>
          <summary>Dry-run details</summary>
          <div className="badge-row">
            <Badge label={`fields: ${dryRun.accepted_publication_fields}`} tone="success" />
            <Badge label={`identifiers: ${dryRun.accepted_identifiers}`} tone={dryRun.accepted_identifiers > 0 ? "success" : "neutral"} />
            <Badge
              label={`full-text: ${dryRun.accepted_full_text_candidates}`}
              tone={dryRun.accepted_full_text_candidates > 0 ? "success" : "neutral"}
            />
            <Badge label={`persons: ${dryRun.accepted_persons}`} tone={dryRun.accepted_persons > 0 ? "success" : "neutral"} />
            <Badge label={`organizations: ${dryRun.accepted_organizations}`} tone={dryRun.accepted_organizations > 0 ? "success" : "neutral"} />
            <Badge label={`skipped: ${dryRun.skipped.length}`} tone={dryRun.skipped.length > 0 ? "warning" : "neutral"} />
          </div>
          <pre className="raw-json">{JSON.stringify(dryRun.payload, null, 2)}</pre>
        </details>
      ) : null}

      {updateResult ? (
        <details open>
          <summary>Update result</summary>
          <div className="badge-row">
            <Badge label={updateResult.updated ? "updated" : "no change"} tone={updateResult.updated ? "success" : "neutral"} />
            <Badge label={`fields changed: ${updateResult.changed_fields.length}`} />
            <Badge label={`identifiers added: ${updateResult.added_identifiers}`} />
            <Badge label={`full-text links added: ${updateResult.added_full_text_candidates}`} />
            <Badge label={`persons added: ${updateResult.added_persons}`} />
            <Badge label={`organizations added: ${updateResult.added_organizations}`} />
          </div>
          {updateResult.changed_fields.length > 0 ? (
            <div>
              <p className="helper-text">Changed fields:</p>
              <div className="badge-row">
                {updateResult.changed_fields.map((field) => (
                  <Badge key={field} label={field} tone="success" />
                ))}
              </div>
            </div>
          ) : null}
          {updateResult.warnings.length > 0 ? (
            <ul className="inline-list">
              {updateResult.warnings.map((warning, idx) => (
                <li key={`${warning}-${idx}`}>{warning}</li>
              ))}
            </ul>
          ) : null}
        </details>
      ) : null}

      {attachResult ? (
        <details open>
          <summary>PDF attach result</summary>
          <div className="badge-row">
            <Badge label={attachResult.attached ? "pdf attached" : "no pdf attached"} tone={attachResult.attached ? "success" : "warning"} />
            <Badge label={`policy: ${attachResult.selection_policy}`} tone={attachResult.selection_policy === "inclusive" ? "warning" : "neutral"} />
            {attachResult.uploaded_filename ? <Badge label={`file: ${attachResult.uploaded_filename}`} /> : null}
          </div>
          {attachResult.selected_pdf_url ? (
            <p className="helper-text">
              Selected URL: <a href={attachResult.selected_pdf_url} target="_blank" rel="noreferrer">{attachResult.selected_pdf_url}</a>
            </p>
          ) : null}
          {attachResult.warnings.length > 0 ? (
            <ul className="inline-list">
              {attachResult.warnings.map((warning, idx) => (
                <li key={`${warning}-${idx}`}>{warning}</li>
              ))}
            </ul>
          ) : null}
          {attachResult.attempted_candidates.length > 0 ? (
            <div className="pure-attempt-list">
              {attachResult.attempted_candidates.map((attempt, idx) => (
                <div key={`${attempt.url}-${idx}`} className="pure-attempt-row">
                  <div className="pure-attempt-head">
                    <Badge label={attempt.outcome.replace(/_/g, " ")} tone={attempt.outcome === "selected" ? "success" : "warning"} />
                    {attempt.quality ? <Badge label={attempt.quality} /> : null}
                  </div>
                  <a href={attempt.url} target="_blank" rel="noreferrer">{attempt.url}</a>
                  {attempt.detail ? <p className="helper-text">{attempt.detail}</p> : null}
                </div>
              ))}
            </div>
          ) : null}
        </details>
      ) : null}
    </section>
  );
}

function toggleSelected(
  id: string,
  setSelected: (updater: (current: Set<string>) => Set<string>) => void,
) {
  setSelected((current) => {
    const next = new Set(current);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    return next;
  });
}

function truncateValue(value: string, maxLength = 120): string {
  if (value.length <= maxLength) return value;
  return `${value.slice(0, maxLength).trim()}...`;
}

function humanizeField(field: string): string {
  return field.replace(/_/g, " ");
}
