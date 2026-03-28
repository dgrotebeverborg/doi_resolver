from __future__ import annotations

from app.connectors.base import BaseConnector
from app.connectors.common import make_identifier, provenance
from app.core.config import Settings
from app.models.domain import Person, SourceResult
from app.sources.types import SourceCategory


class OrcidConnector(BaseConnector):
    source_name = "orcid"
    source_category = SourceCategory.enrichment

    async def fetch(self, doi: str, client, settings: Settings, context: dict | None = None) -> SourceResult:
        context = context or {}
        authors: list[Person] = context.get("authors", [])
        if not authors:
            return SourceResult(
                source=self.source_name,
                source_category=self.source_category.value,
                status="skipped",
                warnings=["No authors available for ORCID enrichment."],
            )

        enriched: list[Person] = []
        for author in authors[: settings.enrichment_max_entities]:
            if any(identifier.type.lower() == "orcid" for identifier in author.identifiers):
                continue
            full_name = author.full_name.strip()
            if not full_name:
                continue
            orcid_id = await _lookup_orcid_id(client, settings, full_name)
            if not orcid_id:
                continue
            enriched_author = author.model_copy(deep=True)
            enriched_author.identifiers.append(
                make_identifier(
                    self.source_name,
                    "orcid",
                    orcid_id,
                    "expanded-search",
                    f"https://orcid.org/{orcid_id}",
                )
            )
            enriched_author.normalization_notes = sorted(
                {*(enriched_author.normalization_notes or []), "ORCID identifier enriched from ORCID registry search."}
            )
            enriched_author.provenance.append(provenance(self.source_name, "orcid-search", orcid_id, note=full_name))
            enriched.append(enriched_author)

        return SourceResult(
            source=self.source_name,
            source_category=self.source_category.value,
            status="success",
            authors=enriched,
            warnings=[] if enriched else ["ORCID enrichment returned no additional identifiers."],
        )


async def _lookup_orcid_id(client, settings: Settings, full_name: str) -> str | None:
    url = f"{settings.orcid_base_url}/expanded-search/"
    query = f'"{full_name}"'
    params = {"q": query}
    headers = {"Accept": "application/json"}
    response = await client.get(url, params=params, headers=headers)
    response.raise_for_status()
    payload = response.json()
    result = payload.get("expanded-result", [])
    if not isinstance(result, list) or not result:
        return None
    first = result[0] if isinstance(result[0], dict) else {}
    value = first.get("orcid-id")
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None
