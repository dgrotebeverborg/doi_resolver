from __future__ import annotations

from app.core.config import Settings
from app.models.domain import Identifier, Person, Publication, RelatedIdentifier, SourceResult
from app.services.resolver import ResolverService


class StubConnector:
    def __init__(self, source_name: str, category: str):
        self.source_name = source_name
        self.category = category

    async def fetch(self, doi: str, client, settings: Settings, context: dict | None = None) -> SourceResult:
        publication_type = _category_publication_type(self.category)
        open_access_status = "gold" if self.category == "open_access" else None
        journal = "Journal A" if self.source_name != "unpaywall" else "Journal B" if self.category == "retraction" else "Journal A"
        year = 2021 if self.source_name == "crossref" else 2022 if self.category == "retraction" else 2021
        is_retracted = True if self.category == "retraction" and self.source_name in {"crossref", "datacite"} else False

        related_identifiers = []
        if self.category == "versioned":
            related_identifiers.append(
                RelatedIdentifier(
                    relation_type="isVersionOf",
                    identifier_type="doi",
                    value="10.1000/base",
                )
            )

        return SourceResult(
            source=self.source_name,
            status="success",
            publication=Publication(
                title=f"{self.category} title",
                journal=journal,
                published_year=year,
                publication_type=publication_type,
                open_access_status=open_access_status,
                record_status="retracted" if is_retracted else "active",
                is_retracted=is_retracted,
                subjects=["energy"] if self.category == "journal_article" else [],
                related_identifiers=related_identifiers,
            ),
            authors=[
                Person(
                    full_name="Ada Lovelace",
                    affiliations=["Joint Research Center"] if self.category in {"journal_article", "biomedical"} else [],
                    identifiers=[Identifier(type="orcid", value="0000-0000-0000-0001")] if self.source_name == "crossref" else [],
                )
            ],
            identifiers=[Identifier(type="doi", value=doi)],
        )


def build_stub_resolver(settings: Settings, category: str) -> ResolverService:
    service = ResolverService(settings)
    service.connectors = {
        "crossref": StubConnector("crossref", category),
        "openalex": StubConnector("openalex", category),
        "unpaywall": StubConnector("unpaywall", category),
        "datacite": StubConnector("datacite", category),
    }
    return service


def category_publication_type(category: str) -> str:
    return _category_publication_type(category)


def _category_publication_type(category: str) -> str:
    if category == "preprint":
        return "preprint"
    if category == "software_dataset":
        return "software"
    if category == "versioned":
        return "dataset"
    return "journal-article"
