import httpx
import pytest

from app.connectors.opencitations import OpenCitationsConnector
from app.core.config import Settings


def test_opencitations_parse_payload() -> None:
    connector = OpenCitationsConnector()
    references_payload = [
        {"cited": "10.1000/ref-one"},
        {"cited": "https://doi.org/10.1000/ref-two"},
    ]
    citations_payload = [
        {"citing": "10.2000/citing-one"},
        {"citing": "https://doi.org/10.2000/citing-two"},
    ]

    result = connector.parse_payload(references_payload, citations_payload)

    assert result.status == "success"
    assert result.source == "opencitations"
    assert result.source_category == "citation"
    assert result.citation_metrics is not None
    assert result.citation_metrics.reference_count == 2
    assert result.citation_metrics.citation_count == 2
    assert [reference.doi for reference in result.references] == ["10.1000/ref-one", "10.1000/ref-two"]
    assert [citation.doi for citation in result.citations] == ["10.2000/citing-one", "10.2000/citing-two"]


@pytest.mark.asyncio
async def test_opencitations_fetch_handles_not_found_as_empty_payload() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"message": "not found"}, request=request)

    connector = OpenCitationsConnector()
    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport, base_url="https://opencitations.net") as client:
        result = await connector.fetch("10.1000/test", client, Settings())

    assert result.status == "success"
    assert result.references == []
    assert result.citations == []
    assert "no references records" in result.warnings[0].lower()
