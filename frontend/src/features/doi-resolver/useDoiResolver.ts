import { useEffect, useState } from "react";
import { checkHealth, fetchSources, resolveDoi } from "../../services/api";
import type { ResolveResponse, SourceDefinition } from "../../types/api";
import { defaultSelectedSources } from "./sourceConfig";

type ResolverState = {
  loading: boolean;
  error: string | null;
  result: ResolveResponse | null;
  sources: SourceDefinition[];
  selectedSources: string[];
  sourcesLoading: boolean;
  apiStatus: "checking" | "up" | "down";
};

export function useDoiResolver() {
  const [state, setState] = useState<ResolverState>({
    loading: false,
    error: null,
    result: null,
    sources: [],
    selectedSources: [],
    sourcesLoading: true,
    apiStatus: "checking",
  });

  useEffect(() => {
    async function loadHealth() {
      try {
        const healthy = await checkHealth();
        setState((prev) => ({ ...prev, apiStatus: healthy ? "up" : "down" }));
      } catch {
        setState((prev) => ({ ...prev, apiStatus: "down" }));
      }
    }

    async function loadSources() {
      try {
        const sources = await fetchSources();
        setState((prev) => ({
          ...prev,
          sources,
          selectedSources: defaultSelectedSources(sources),
          sourcesLoading: false,
        }));
      } catch (error) {
        setState((prev) => ({
          ...prev,
          sourcesLoading: false,
          error: error instanceof Error ? error.message : "Failed to load source configuration",
        }));
      }
    }
    void loadHealth();
    void loadSources();
  }, []);

  async function submit(doi: string, selectedSources: string[]) {
    setState((prev) => ({ ...prev, loading: true, error: null }));
    try {
      const result = await resolveDoi(doi, selectedSources);
      setState((prev) => ({ ...prev, loading: false, error: null, result, selectedSources }));
    } catch (error) {
      setState((prev) => ({
        ...prev,
        loading: false,
        error: error instanceof Error ? error.message : "Failed to resolve DOI",
        result: null,
      }));
    }
  }

  function setSelectedSources(selectedSources: string[]) {
    setState((prev) => ({ ...prev, selectedSources }));
  }

  return {
    ...state,
    submit,
    setSelectedSources,
  };
}
