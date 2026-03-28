from __future__ import annotations

import httpx
import pytest

from app.main import app
from app.schemas.pure import PureAttachPdfResponse
from app.services.pure_enrichment import PureEnrichmentService


@pytest.mark.contract
@pytest.mark.asyncio
async def test_attach_pdf_route_forwards_policy_flag(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, bool] = {}

    async def fake_attach_pdf(self: PureEnrichmentService, request):  # noqa: ANN001
        captured["include_weak_pdf_candidates"] = request.include_weak_pdf_candidates
        return PureAttachPdfResponse(
            doi=request.doi,
            attached=False,
            selection_policy="inclusive" if request.include_weak_pdf_candidates else "safe",
            warnings=["stubbed"],
        )

    monkeypatch.setattr(PureEnrichmentService, "attach_pdf", fake_attach_pdf)

    payload = {
        "doi": "10.1000/example",
        "include_weak_pdf_candidates": True,
        "full_text_candidates": [],
    }
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver") as client:
        response = await client.post("/pure/enrichment/attach-pdf", json=payload)

    assert response.status_code == 200
    body = response.json()
    assert captured["include_weak_pdf_candidates"] is True
    assert body["selection_policy"] == "inclusive"
