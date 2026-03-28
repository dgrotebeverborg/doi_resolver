import httpx
import pytest

from app.connectors.ror import RorConnector
from app.core.config import Settings
from app.models.domain import Organization


@pytest.mark.asyncio
async def test_ror_enrichment_adds_identifier(monkeypatch) -> None:
    async def fake_lookup(client, settings, organization_name):  # noqa: ANN001
        return {"id": "https://ror.org/03yrm5c26", "name": "Joint Research Center"}

    monkeypatch.setattr("app.connectors.ror._lookup_ror", fake_lookup)

    connector = RorConnector()
    async with httpx.AsyncClient() as client:
        result = await connector.fetch(
            doi="10.1000/test",
            client=client,
            settings=Settings(enrichment_max_entities=3),
            context={"organizations": [Organization(name="JRC")]},
        )

    assert result.status == "success"
    assert result.organizations
    assert any(identifier.type == "ror" for identifier in result.organizations[0].identifiers)

