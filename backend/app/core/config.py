from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "DOI Resolver"
    app_env: str = "development"
    request_timeout_seconds: float = 10.0
    retry_attempts: int = 2
    retry_backoff_seconds: float = 0.3
    user_agent_email: str | None = None
    enabled_sources: list[str] = Field(
        default_factory=lambda: [
            "crossref",
            "openalex",
            "unpaywall",
            "datacite",
            "europepmc",
            "orcid",
            "ror",
            "semantic_scholar",
            "opencitations",
            "core",
        ]
    )

    crossref_base_url: str = "https://api.crossref.org"
    openalex_base_url: str = "https://api.openalex.org"
    unpaywall_base_url: str = "https://api.unpaywall.org/v2"
    datacite_base_url: str = "https://api.datacite.org"
    europepmc_base_url: str = "https://www.ebi.ac.uk/europepmc/webservices/rest"
    orcid_base_url: str = "https://pub.orcid.org/v3.0"
    ror_base_url: str = "https://api.ror.org"
    semantic_scholar_base_url: str = "https://api.semanticscholar.org/graph/v1"
    semantic_scholar_api_key: str | None = None
    opencitations_base_url: str = "https://opencitations.net/index/coci/api/v1"
    core_base_url: str = "https://api.core.ac.uk/v3"
    core_api_key: str | None = None
    pure_base_url: str | None = None
    pure_apikey: str | None = None
    unpaywall_email: str = "replace-with-email@example.com"
    enrichment_max_entities: int = 5
    pure_pdf_max_bytes: int = 25_000_000
    pure_pdf_transfer_timeout_seconds: float = 300.0

    source_priority: list[str] = Field(
        default_factory=lambda: ["crossref", "openalex", "unpaywall", "datacite", "europepmc"]
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
