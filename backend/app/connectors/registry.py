from app.connectors.base import BaseConnector
from app.sources.registry import get_connectors as get_registered_connectors


def get_connectors() -> dict[str, BaseConnector]:
    return get_registered_connectors()
