import httpx
from fastapi import APIRouter, Depends, HTTPException

from app.core.config import Settings, get_settings
from app.schemas.pure import (
    PureAttachPdfRequest,
    PureAttachPdfResponse,
    PureEnrichmentDryRunRequest,
    PureEnrichmentDryRunResponse,
    PureEnrichmentUpdateRequest,
    PureEnrichmentUpdateResponse,
)
from app.services.pure_enrichment import PureEnrichmentService

router = APIRouter()


@router.post("/pure/enrichment/dry-run", response_model=PureEnrichmentDryRunResponse)
async def pure_enrichment_dry_run(
    payload: PureEnrichmentDryRunRequest,
    settings: Settings = Depends(get_settings),
) -> PureEnrichmentDryRunResponse:
    service = PureEnrichmentService(settings)
    try:
        return await service.dry_run(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/pure/enrichment/update", response_model=PureEnrichmentUpdateResponse)
async def pure_enrichment_update(
    payload: PureEnrichmentUpdateRequest,
    settings: Settings = Depends(get_settings),
) -> PureEnrichmentUpdateResponse:
    service = PureEnrichmentService(settings)
    try:
        return await service.update(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except httpx.HTTPStatusError as exc:
        raw = (exc.response.text or "").strip().replace("\n", " ")
        snippet = f" {raw[:240]}" if raw else ""
        detail = f"PURE HTTP error ({exc.response.status_code}) while applying update.{snippet}"
        raise HTTPException(status_code=502, detail=detail) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"PURE request failed: {exc.__class__.__name__}: {exc!r}") from exc


@router.post("/pure/enrichment/attach-pdf", response_model=PureAttachPdfResponse)
async def pure_attach_pdf(
    payload: PureAttachPdfRequest,
    settings: Settings = Depends(get_settings),
) -> PureAttachPdfResponse:
    service = PureEnrichmentService(settings)
    try:
        return await service.attach_pdf(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except httpx.HTTPStatusError as exc:
        raw = (exc.response.text or "").strip().replace("\n", " ")
        snippet = f" {raw[:240]}" if raw else ""
        detail = f"PURE HTTP error ({exc.response.status_code}) while attaching PDF.{snippet}"
        raise HTTPException(status_code=502, detail=detail) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"PURE request failed: {exc.__class__.__name__}: {exc!r}") from exc
