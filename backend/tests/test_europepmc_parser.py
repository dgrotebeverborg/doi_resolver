from app.connectors.europepmc import EuropePmcConnector


def test_europepmc_parse_payload() -> None:
    connector = EuropePmcConnector()
    payload = {
        "resultList": {
            "result": [
                {
                    "doi": "10.1000/test-doi",
                    "title": "Europe PMC title",
                    "abstractText": "Biomedical abstract",
                    "journalTitle": "Bio Journal",
                    "pubYear": "2023",
                    "pubType": "Journal Article",
                    "isOpenAccess": "Y",
                    "pmid": "12345",
                    "pmcid": "PMC999",
                    "authorList": {"author": [{"fullName": "Ada Lovelace"}]},
                    "fullTextUrlList": {"fullTextUrl": [{"url": "https://example.org/fulltext", "documentStyle": "pdf", "site": "PMC"}]},
                }
            ]
        }
    }

    result = connector.parse_payload(payload)

    assert result.status == "success"
    assert result.publication is not None
    assert result.publication.open_access_status == "open"
    assert result.publication.related_identifiers
    assert any(identifier.type == "pmid" for identifier in result.identifiers)
    assert result.authors[0].full_name == "Ada Lovelace"
    assert result.full_text_candidates
    assert result.full_text_candidates[0].link_type == "pdf"
