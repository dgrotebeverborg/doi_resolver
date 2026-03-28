from pydantic import BaseModel, Field


class ResolveRequest(BaseModel):
    doi: str = Field(min_length=1, max_length=512)
    selected_sources: list[str] | None = None
