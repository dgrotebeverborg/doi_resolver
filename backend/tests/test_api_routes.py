import httpx
import pytest
from fastapi import HTTPException

from app.api.routes.resolve import resolve_doi
from app.core.config import Settings
from app.main import app
from app.schemas.resolve import ResolveRequest

pytestmark = [pytest.mark.contract]


@pytest.mark.asyncio
async def test_health_endpoint() -> None:
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver") as client:
        response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.asyncio
async def test_resolve_invalid_doi_returns_400() -> None:
    with pytest.raises(HTTPException) as exc:
        await resolve_doi(ResolveRequest(doi="not-a-doi"), settings=Settings())
    assert exc.value.status_code == 400
    assert "Invalid DOI" in str(exc.value.detail)
