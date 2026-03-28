import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { PureEnrichmentPanel } from "./PureEnrichmentPanel";
import type { ResolveResponse } from "../types/api";

vi.mock("../services/api", () => ({
  previewPureEnrichment: vi.fn(),
  applyPureEnrichment: vi.fn(),
  attachPurePdf: vi.fn(),
}));

function buildResultWithRiskyOnlyPdfCandidate(): ResolveResponse {
  return {
    normalized_doi: "10.1000/example",
    requested_sources: ["crossref", "openalex", "pure"],
    selected_comparison_sources: ["crossref", "openalex", "pure"],
    selected_enrichment_sources: [],
    selected_citation_sources: [],
    selected_fulltext_sources: [],
    successful_sources: ["crossref", "openalex", "pure"],
    failed_sources: [],
    source_results: [
      {
        source: "crossref",
        source_category: "comparison",
        status: "success",
        warnings: [],
        authors: [],
        organizations: [],
        identifiers: [],
        full_text_candidates: [],
        references: [],
        citations: [],
      },
      {
        source: "openalex",
        source_category: "comparison",
        status: "success",
        warnings: [],
        authors: [],
        organizations: [],
        identifiers: [],
        full_text_candidates: [],
        references: [],
        citations: [],
      },
      {
        source: "pure",
        source_category: "comparison",
        status: "success",
        warnings: [],
        authors: [],
        organizations: [],
        identifiers: [],
        full_text_candidates: [],
        references: [],
        citations: [],
        raw: { items: [{ uuid: "pure-uuid" }] },
      },
    ],
    publication: {
      title: "Example title",
      status_notes: [],
      subjects: [],
      keywords: [],
      related_identifiers: [],
      provenance: [],
    },
    authors: [],
    organizations: [],
    identifiers: [],
    comparison: {
      fields: [
        {
          field: "title",
          status: "exact_match",
          merged_value: "Example title",
          values_by_source: {
            pure: null,
            crossref: "Example title",
            openalex: "Example title",
          },
        },
      ],
    },
    full_text: {
      summary: {
        has_any_full_text_candidate: true,
        best_candidate: null,
        candidate_count: 1,
        open_candidate_count: 1,
        likely_open_candidate_count: 0,
        restricted_candidate_count: 0,
        sources_with_candidates: ["crossref"],
        warnings: [],
      },
      candidates: [
        {
          id: "ft1",
          source: "crossref",
          source_category: "comparison",
          url: "https://publisher.example.org/article/10.1000/example",
          label: "pdf-link",
          link_type: "pdf",
          format: "unknown",
          access_status: "open",
          is_best_candidate: false,
          is_primary_from_source: true,
          host_type: "publisher",
          version: null,
          license: null,
          domain: "publisher.example.org",
          notes: [],
          provenance: [],
          raw_fields: {},
        },
      ],
      source_results: [],
      warnings: [],
    },
    citation_summary: {
      total_references: 0,
      total_citations: 0,
      citation_sources_with_data: [],
    },
    citation_metrics: {},
    references: [],
    citations: [],
    citation_sources: [],
    warnings: [],
    errors: [],
  };
}

describe("PureEnrichmentPanel", () => {
  it("keeps Attach PDF disabled for risky-only candidates until risky mode is enabled", () => {
    render(<PureEnrichmentPanel result={buildResultWithRiskyOnlyPdfCandidate()} />);

    const attachButton = screen.getByRole("button", { name: "Attach PDF to PURE" });
    expect(attachButton).toBeDisabled();
    expect(screen.getByText("No direct PDF candidates available. Enable risky mode to try more links.")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Include risky PDF candidates" }));

    expect(attachButton).toBeEnabled();
    expect(screen.getByText("risky mode on")).toBeInTheDocument();
  });
});
