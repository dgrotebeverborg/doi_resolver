import pytest
import httpx

from app.main import app


@pytest.mark.asyncio
async def test_sources_endpoint_returns_typed_catalog() -> None:
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver") as client:
        response = await client.get("/sources")
    assert response.status_code == 200
    payload = response.json()
    assert isinstance(payload, list)
    assert any(item["id"] == "crossref" and item["category"] == "comparison" for item in payload)
    assert any(item["id"] == "orcid" and item["category"] == "enrichment" for item in payload)
    assert any(item["id"] == "pure" and item["category"] == "comparison" for item in payload)
    assert any(item["id"] == "semantic_scholar" and item["category"] == "citation" for item in payload)
    assert any(item["id"] == "semantic_scholar" and item["visible_in_citations"] is True for item in payload)
    assert any(item["id"] == "core" and item["category"] == "fulltext" for item in payload)
    assert any(item["id"] == "crossref" and item["visible_in_fulltext"] is True for item in payload)
