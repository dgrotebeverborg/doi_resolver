import type { SourceCategory, SourceDefinition } from "../../types/api";

export function sourceIdsByCategory(sources: SourceDefinition[], category: SourceCategory): string[] {
  return sources.filter((source) => source.category === category).map((source) => source.id);
}

export function defaultSelectedSources(sources: SourceDefinition[]): string[] {
  return sources.filter((source) => source.default_enabled).map((source) => source.id);
}

export function allSelectedSources(sources: SourceDefinition[]): string[] {
  return sources.map((source) => source.id);
}

export function coreOnlySelectedSources(sources: SourceDefinition[]): string[] {
  return sourceIdsByCategory(sources, "comparison");
}

export function metadataOnlySelectedSources(sources: SourceDefinition[]): string[] {
  return sources.filter((source) => source.category !== "citation" && source.category !== "fulltext").map((source) => source.id);
}

export function sourceByIdMap(sources: SourceDefinition[]): Record<string, SourceDefinition> {
  return Object.fromEntries(sources.map((source) => [source.id, source]));
}
