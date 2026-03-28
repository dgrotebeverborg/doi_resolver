import httpx
import pytest

from app.connectors.orcid import OrcidConnector
from app.core.config import Settings
from app.models.domain import Person


@pytest.mark.asyncio
async def test_orcid_enrichment_adds_identifier(monkeypatch) -> None:
    async def fake_lookup(client, settings, full_name):  # noqa: ANN001
        return "0000-0000-0000-1234"

    monkeypatch.setattr("app.connectors.orcid._lookup_orcid_id", fake_lookup)

    connector = OrcidConnector()
    async with httpx.AsyncClient() as client:
        result = await connector.fetch(
            doi="10.1000/test",
            client=client,
            settings=Settings(enrichment_max_entities=3),
            context={"authors": [Person(full_name="Ada Lovelace")]},
        )

    assert result.status == "success"
    assert result.authors
    assert any(identifier.type == "orcid" for identifier in result.authors[0].identifiers)

