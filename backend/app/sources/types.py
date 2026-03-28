from __future__ import annotations

from enum import Enum

from pydantic import BaseModel


class SourceCategory(str, Enum):
    comparison = "comparison"
    enrichment = "enrichment"
    citation = "citation"
    fulltext = "fulltext"


class SourceDefinition(BaseModel):
    id: str
    label: str
    description: str
    category: SourceCategory
    default_enabled: bool = True
    visible_in_comparison: bool = False
    visible_in_citations: bool = False
    visible_in_enrichment: bool = False
    visible_in_fulltext: bool = False
