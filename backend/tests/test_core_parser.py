from app.connectors.core import CoreConnector


def test_core_parse_payload_extracts_fulltext_candidates() -> None:
    connector = CoreConnector()
    payload = {
        "doi": "10.1000/test",
        "downloadUrl": "https://core.example/paper.pdf",
        "fullTextLink": "https://core.example/paper",
        "sourceFulltextUrls": ["https://repository.example/record"],
        "documentType": "article",
        "license": "cc-by",
    }

    result = connector.parse_payload(payload)

    assert result.status == "success"
    assert len(result.full_text_candidates) == 3
    assert any(item.link_type == "pdf" for item in result.full_text_candidates)
