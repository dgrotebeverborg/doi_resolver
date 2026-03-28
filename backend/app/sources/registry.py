from __future__ import annotations

from app.core.config import Settings
from app.connectors.base import BaseConnector
from app.connectors.core import CoreConnector
from app.connectors.crossref import CrossrefConnector
from app.connectors.datacite import DataCiteConnector
from app.connectors.europepmc import EuropePmcConnector
from app.connectors.openalex import OpenAlexConnector
from app.connectors.opencitations import OpenCitationsConnector
from app.connectors.orcid import OrcidConnector
from app.connectors.pure import PureConnector
from app.connectors.ror import RorConnector
from app.connectors.semantic_scholar import SemanticScholarConnector
from app.connectors.unpaywall import UnpaywallConnector
from app.sources.types import SourceCategory, SourceDefinition


SOURCE_DEFINITIONS = [
    SourceDefinition(
        id="crossref",
        label="Crossref",
        description="Core publication metadata",
        category=SourceCategory.comparison,
        default_enabled=True,
        visible_in_comparison=True,
        visible_in_fulltext=True,
    ),
    SourceDefinition(
        id="openalex",
        label="OpenAlex",
        description="Publication, authors, and institutions",
        category=SourceCategory.comparison,
        default_enabled=True,
        visible_in_comparison=True,
    ),
    SourceDefinition(
        id="unpaywall",
        label="Unpaywall",
        description="Open access status and locations",
        category=SourceCategory.comparison,
        default_enabled=True,
        visible_in_comparison=True,
        visible_in_fulltext=True,
    ),
    SourceDefinition(
        id="datacite",
        label="DataCite",
        description="Datasets, software, and repository metadata",
        category=SourceCategory.comparison,
        default_enabled=True,
        visible_in_comparison=True,
    ),
    SourceDefinition(
        id="europepmc",
        label="Europe PMC",
        description="Biomedical identifiers and metadata",
        category=SourceCategory.comparison,
        default_enabled=True,
        visible_in_comparison=True,
        visible_in_fulltext=True,
    ),
    SourceDefinition(
        id="orcid",
        label="ORCID",
        description="Author identifier enrichment",
        category=SourceCategory.enrichment,
        default_enabled=True,
        visible_in_enrichment=True,
    ),
    SourceDefinition(
        id="pure",
        label="Pure",
        description="CRIS publication metadata and institutional records",
        category=SourceCategory.comparison,
        default_enabled=False,
        visible_in_comparison=True,
    ),
    SourceDefinition(
        id="ror",
        label="ROR",
        description="Organization normalization and identifiers",
        category=SourceCategory.enrichment,
        default_enabled=True,
        visible_in_enrichment=True,
    ),
    SourceDefinition(
        id="semantic_scholar",
        label="Semantic Scholar",
        description="Citation graph, references, and citation counts",
        category=SourceCategory.citation,
        default_enabled=True,
        visible_in_citations=True,
    ),
    SourceDefinition(
        id="opencitations",
        label="OpenCitations",
        description="Open citation links and references",
        category=SourceCategory.citation,
        default_enabled=True,
        visible_in_citations=True,
    ),
    SourceDefinition(
        id="core",
        label="CORE",
        description="Repository full text discovery links",
        category=SourceCategory.fulltext,
        default_enabled=True,
        visible_in_fulltext=True,
    ),
]

CONNECTOR_CLASSES: dict[str, type[BaseConnector]] = {
    "crossref": CrossrefConnector,
    "openalex": OpenAlexConnector,
    "unpaywall": UnpaywallConnector,
    "datacite": DataCiteConnector,
    "europepmc": EuropePmcConnector,
    "orcid": OrcidConnector,
    "pure": PureConnector,
    "ror": RorConnector,
    "semantic_scholar": SemanticScholarConnector,
    "opencitations": OpenCitationsConnector,
    "core": CoreConnector,
}


def get_source_definitions(settings: Settings | None = None) -> list[SourceDefinition]:
    definitions = [item.model_copy(deep=True) for item in SOURCE_DEFINITIONS]
    if settings:
        for item in definitions:
            if item.id == "pure":
                item.default_enabled = bool(settings.pure_base_url and settings.pure_apikey)
                break
    return definitions


def get_source_definition_map(settings: Settings | None = None) -> dict[str, SourceDefinition]:
    return {item.id: item for item in get_source_definitions(settings)}


def get_default_source_ids(settings: Settings | None = None) -> list[str]:
    return [item.id for item in get_source_definitions(settings) if item.default_enabled]


def get_connectors() -> dict[str, BaseConnector]:
    return {source_id: connector_cls() for source_id, connector_cls in CONNECTOR_CLASSES.items()}


def get_sources_by_category(category: SourceCategory, source_ids: list[str]) -> list[str]:
    definitions = get_source_definition_map()
    return [source_id for source_id in source_ids if source_id in definitions and definitions[source_id].category == category]
