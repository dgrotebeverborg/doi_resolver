from fastapi import APIRouter, Depends, HTTPException

from app.core.config import Settings, get_settings
from app.models.domain import ResolveResponse
from app.schemas.resolve import ResolveRequest
from app.services.resolver import ResolverService

router = APIRouter()


@router.post("/resolve", response_model=ResolveResponse)
async def resolve_doi(
    payload: ResolveRequest,
    settings: Settings = Depends(get_settings),
) -> ResolveResponse:
    service = ResolverService(settings)
    try:
        return await service.resolve(payload.doi, selected_sources=payload.selected_sources)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
