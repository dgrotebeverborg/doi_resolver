from __future__ import annotations

from app.connectors.base import BaseConnector
from app.connectors.common import make_identifier, provenance
from app.core.config import Settings
from app.models.domain import Organization, SourceResult
from app.sources.types import SourceCategory


class RorConnector(BaseConnector):
    source_name = "ror"
    source_category = SourceCategory.enrichment

    async def fetch(self, doi: str, client, settings: Settings, context: dict | None = None) -> SourceResult:
        context = context or {}
        organizations: list[Organization] = context.get("organizations", [])
        if not organizations:
            return SourceResult(
                source=self.source_name,
                source_category=self.source_category.value,
                status="skipped",
                warnings=["No organizations available for ROR enrichment."],
            )

        enriched: list[Organization] = []
        for org in organizations[: settings.enrichment_max_entities]:
            if any(identifier.type.lower() == "ror" for identifier in org.identifiers):
                continue
            if not org.name.strip():
                continue
            match = await _lookup_ror(client, settings, org.name)
            if not match:
                continue
            enriched_org = org.model_copy(deep=True)
            enriched_org.identifiers.append(
                make_identifier(
                    self.source_name,
                    "ror",
                    match["id"].split("/")[-1],
                    "organizations.search",
                    match["id"],
                )
            )
            enriched_org.name_variants = sorted({*enriched_org.name_variants, org.name, match["name"]})
            enriched_org.normalization_notes = sorted(
                {*(enriched_org.normalization_notes or []), "Organization normalized/enriched using ROR search."}
            )
            enriched_org.provenance.append(provenance(self.source_name, "ror-match", match["name"], note=org.name))
            enriched.append(enriched_org)

        return SourceResult(
            source=self.source_name,
            source_category=self.source_category.value,
            status="success",
            organizations=enriched,
            warnings=[] if enriched else ["ROR enrichment returned no additional organization identifiers."],
        )


async def _lookup_ror(client, settings: Settings, organization_name: str) -> dict | None:
    url = f"{settings.ror_base_url}/organizations"
    params = {"query": organization_name}
    response = await client.get(url, params=params)
    response.raise_for_status()
    payload = response.json()
    items = payload.get("items", [])
    if not isinstance(items, list) or not items:
        return None
    first = items[0] if isinstance(items[0], dict) else {}
    if not isinstance(first.get("id"), str) or not isinstance(first.get("name"), str):
        return None
    return {"id": first["id"], "name": first["name"]}

