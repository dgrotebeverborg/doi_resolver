from app.connectors.openalex import OpenAlexConnector


def test_openalex_parse_payload_rich_metadata() -> None:
    connector = OpenAlexConnector()
    payload = {
        "id": "https://openalex.org/W123",
        "doi": "https://doi.org/10.1000/test-doi",
        "title": "OpenAlex Test Title",
        "publication_year": 2025,
        "publication_date": "2025-02-04",
        "type": "article",
        "language": "en",
        "cited_by_count": 12,
        "referenced_works_count": 20,
        "referenced_works": ["https://openalex.org/W999"],
        "is_retracted": False,
        "ids": {"pmid": "https://pubmed.ncbi.nlm.nih.gov/12345/"},
        "primary_location": {
            "landing_page_url": "https://example.org/article",
            "source": {
                "display_name": "Journal of Open Metadata",
                "host_organization_name": "Open Metadata Press",
            },
        },
        "biblio": {"volume": "10", "issue": "2", "first_page": "100", "last_page": "108"},
        "open_access": {"oa_status": "gold", "oa_url": "https://example.org/pdf"},
        "abstract_inverted_index": {"OpenAlex": [0], "abstract": [1], "test": [2]},
        "concepts": [{"display_name": "Earth Science"}],
        "keywords": [{"display_name": "Granular flow"}],
        "authorships": [
            {
                "author": {
                    "display_name": "Ada Lovelace",
                    "id": "https://openalex.org/A123",
                },
                "institutions": [],
            }
        ],
    }

    result = connector.parse_payload(payload)

    assert result.status == "success"
    assert result.publication is not None
    assert result.publication.publisher == "Open Metadata Press"
    assert result.publication.pages == "100-108"
    assert result.publication.open_access_status == "gold"
    assert result.publication.abstract == "OpenAlex abstract test"
    assert "Earth Science" in result.publication.subjects
    assert "Granular flow" in result.publication.keywords
    assert result.publication.record_status == "active"
    assert result.publication.related_identifiers
    assert result.authors[0].full_name == "Ada Lovelace"
    assert any(identifier.type == "openalex_author" and identifier.value == "A123" for identifier in result.authors[0].identifiers)
