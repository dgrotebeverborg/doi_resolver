from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.sources.registry import get_source_definitions
from app.sources.types import SourceDefinition

router = APIRouter()


@router.get("/sources", response_model=list[SourceDefinition])
async def list_sources(settings: Settings = Depends(get_settings)) -> list[SourceDefinition]:
    return get_source_definitions(settings)
