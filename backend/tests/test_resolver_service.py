import httpx
import pytest

from app.core.config import Settings
from app.models.domain import SourceResult
from app.services.resolver import ResolverService

pytestmark = [pytest.mark.integration]


class _RetrySuccessConnector:
    source_name = "dummy"

    def __init__(self) -> None:
        self.calls = 0

    async def fetch(self, doi: str, client: httpx.AsyncClient, settings: Settings, context: dict | None = None) -> SourceResult:
        self.calls += 1
        request = httpx.Request("GET", "https://example.org")
        if self.calls == 1:
            raise httpx.ReadTimeout("timed out", request=request)
        return SourceResult(source=self.source_name, status="success")


class _RateLimitConnector:
    source_name = "dummy"

    async def fetch(self, doi: str, client: httpx.AsyncClient, settings: Settings, context: dict | None = None) -> SourceResult:
        request = httpx.Request("GET", "https://example.org")
        response = httpx.Response(429, request=request)
        raise httpx.HTTPStatusError("rate limited", request=request, response=response)


class _SemanticRateLimitConnector:
    source_name = "semantic_scholar"

    async def fetch(self, doi: str, client: httpx.AsyncClient, settings: Settings, context: dict | None = None) -> SourceResult:
        request = httpx.Request("GET", "https://api.semanticscholar.org")
        response = httpx.Response(429, request=request)
        raise httpx.HTTPStatusError("rate limited", request=request, response=response)


@pytest.mark.asyncio
async def test_call_connector_retries_timeout_then_succeeds() -> None:
    settings = Settings(retry_attempts=1, retry_backoff_seconds=0.0)
    service = ResolverService(settings)
    connector = _RetrySuccessConnector()
    async with httpx.AsyncClient() as client:
        result = await service._call_connector(connector, "10.1000/test", client)

    assert result.status == "success"
    assert connector.calls == 2


@pytest.mark.asyncio
async def test_call_connector_classifies_rate_limit_error() -> None:
    settings = Settings(retry_attempts=0, retry_backoff_seconds=0.0)
    service = ResolverService(settings)
    connector = _RateLimitConnector()
    async with httpx.AsyncClient() as client:
        result = await service._call_connector(connector, "10.1000/test", client)

    assert result.status == "error"
    assert result.error_type == "rate_limited"
    assert result.error == "HTTP 429"


@pytest.mark.asyncio
async def test_call_connector_adds_semantic_scholar_rate_limit_guidance() -> None:
    settings = Settings(retry_attempts=0, retry_backoff_seconds=0.0)
    service = ResolverService(settings)
    connector = _SemanticRateLimitConnector()
    async with httpx.AsyncClient() as client:
        result = await service._call_connector(connector, "10.1000/test", client)

    assert result.status == "error"
    assert result.error_type == "rate_limited"
    assert any("SEMANTIC_SCHOLAR_API_KEY" in warning for warning in result.warnings)
