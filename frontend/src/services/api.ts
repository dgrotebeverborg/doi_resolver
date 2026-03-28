import type {
  PureAttachPdfRequest,
  PureAttachPdfResponse,
  PureEnrichmentDryRunRequest,
  PureEnrichmentDryRunResponse,
  PureEnrichmentUpdateRequest,
  PureEnrichmentUpdateResponse,
  ResolveResponse,
  SourceDefinition,
} from "../types/api";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

async function fetchJson(input: string, init?: RequestInit): Promise<Response> {
  try {
    return await fetch(input, init);
  } catch (cause) {
    const message = cause instanceof Error ? cause.message : "unknown network error";
    throw new Error(`Network request failed for ${input}: ${message}`);
  }
}

export async function resolveDoi(doi: string, selectedSources: string[]): Promise<ResolveResponse> {
  const endpoint = `${API_BASE_URL}/resolve`;
  const response = await fetchJson(endpoint, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ doi, selected_sources: selectedSources }),
  });

  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    const detail = body.detail ? String(body.detail) : "Request failed";
    throw new Error(detail);
  }

  return (await response.json()) as ResolveResponse;
}

export async function fetchSources(): Promise<SourceDefinition[]> {
  const response = await fetchJson(`${API_BASE_URL}/sources`);
  if (!response.ok) {
    throw new Error("Failed to load source configuration");
  }
  return (await response.json()) as SourceDefinition[];
}

export async function checkHealth(): Promise<boolean> {
  const response = await fetchJson(`${API_BASE_URL}/health`);
  if (!response.ok) return false;
  const body = await response.json().catch(() => ({}));
  return body?.status === "ok";
}

export async function previewPureEnrichment(
  payload: PureEnrichmentDryRunRequest,
): Promise<PureEnrichmentDryRunResponse> {
  const endpoint = `${API_BASE_URL}/pure/enrichment/dry-run`;
  const response = await fetchJson(endpoint, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    const detail = body.detail ? String(body.detail) : "PURE dry-run failed";
    throw new Error(detail);
  }

  return (await response.json()) as PureEnrichmentDryRunResponse;
}

export async function applyPureEnrichment(
  payload: PureEnrichmentUpdateRequest,
): Promise<PureEnrichmentUpdateResponse> {
  const endpoint = `${API_BASE_URL}/pure/enrichment/update`;
  const response = await fetchJson(endpoint, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    const detail = body.detail ? String(body.detail) : "PURE update failed";
    throw new Error(detail);
  }
  return (await response.json()) as PureEnrichmentUpdateResponse;
}

export async function attachPurePdf(
  payload: PureAttachPdfRequest,
): Promise<PureAttachPdfResponse> {
  const endpoint = `${API_BASE_URL}/pure/enrichment/attach-pdf`;
  const response = await fetchJson(endpoint, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    const detail = body.detail ? String(body.detail) : "PURE PDF attach failed";
    throw new Error(detail);
  }
  return (await response.json()) as PureAttachPdfResponse;
}
