import httpx
import pytest

from app.connectors.semantic_scholar import SemanticScholarConnector
from app.core.config import Settings


def test_semantic_scholar_parse_payload() -> None:
    connector = SemanticScholarConnector()
    payload = {
        "title": "Example Paper",
        "citationCount": 42,
        "referenceCount": 5,
        "references": [
            {"title": "Ref A", "externalIds": {"DOI": "10.1000/ref-a"}},
            {"title": "Ref B", "externalIds": {}},
        ],
        "citations": [
            {"title": "Citing A", "externalIds": {"DOI": "10.2000/citing-a"}},
            {"title": "Citing B", "externalIds": {}},
        ],
    }

    result = connector.parse_payload(payload)

    assert result.status == "success"
    assert result.source == "semantic_scholar"
    assert result.source_category == "citation"
    assert result.citation_metrics is not None
    assert result.citation_metrics.citation_count == 42
    assert result.citation_metrics.reference_count == 5
    assert len(result.references) == 2
    assert len(result.citations) == 2
    assert result.references[0].doi == "10.1000/ref-a"
    assert result.citations[0].doi == "10.2000/citing-a"


@pytest.mark.asyncio
async def test_semantic_scholar_fetch_sends_api_key_when_present() -> None:
    seen_api_key = {"value": None}

    async def handler(request: httpx.Request) -> httpx.Response:
        seen_api_key["value"] = request.headers.get("x-api-key")
        return httpx.Response(200, json={"references": [], "citations": []}, request=request)

    connector = SemanticScholarConnector()
    transport = httpx.MockTransport(handler)
    settings = Settings(semantic_scholar_api_key="test-key")
    async with httpx.AsyncClient(transport=transport) as client:
        result = await connector.fetch("10.1000/test", client, settings)

    assert result.status == "success"
    assert seen_api_key["value"] == "test-key"
