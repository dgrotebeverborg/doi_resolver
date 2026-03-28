from __future__ import annotations

from abc import ABC, abstractmethod

import httpx

from app.core.config import Settings
from app.models.domain import SourceResult
from app.sources.types import SourceCategory


class BaseConnector(ABC):
    source_name: str
    source_category: SourceCategory

    @abstractmethod
    async def fetch(
        self,
        doi: str,
        client: httpx.AsyncClient,
        settings: Settings,
        context: dict | None = None,
    ) -> SourceResult:
        raise NotImplementedError
