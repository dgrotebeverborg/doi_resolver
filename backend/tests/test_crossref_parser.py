from app.connectors.crossref import CrossrefConnector


def test_crossref_parse_payload() -> None:
    connector = CrossrefConnector()
    payload = {
        "message": {
            "DOI": "10.1000/test-doi",
            "title": ["A Test Publication"],
            "container-title": ["Journal of Tests"],
            "type": "journal-article",
            "URL": "https://doi.org/10.1000/test-doi",
            "published-online": {"date-parts": [[2024, 5, 1]]},
            "author": [
                {
                    "given": "Ada",
                    "family": "Lovelace",
                    "ORCID": "https://orcid.org/0000-0002-1825-0097",
                    "affiliation": [{"name": "Analytical Engine Institute"}],
                }
            ],
            "ISSN": ["1234-5678"],
            "relation": {
                "is-version-of": [{"id": "10.1000/base"}],
            },
            "link": [
                {
                    "URL": "https://publisher.example/test.pdf",
                    "content-type": "application/pdf",
                    "content-version": "vor",
                    "intended-application": "text-mining",
                }
            ],
        }
    }

    result = connector.parse_payload(payload)

    assert result.status == "success"
    assert result.publication is not None
    assert result.publication.title == "A Test Publication"
    assert result.publication.published_year == 2024
    assert len(result.authors) == 1
    assert result.authors[0].full_name == "Ada Lovelace"
    assert any(identifier.type == "doi" for identifier in result.identifiers)
    assert result.publication.related_identifiers
    assert len(result.full_text_candidates) == 1
    assert result.full_text_candidates[0].link_type == "text_mining"
