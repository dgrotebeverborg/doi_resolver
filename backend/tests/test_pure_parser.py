import pytest

from app.connectors.pure import (
    PureConnector,
    _build_search_url,
    _build_url_candidates,
    _extract_doi_value,
    _fetch_by_bounded_doi_scan,
    _fetch_first_payload,
    _payload_has_records,
    _record_contains_doi,
)

pytestmark = [pytest.mark.pure, pytest.mark.unit]


def test_pure_parse_payload_extracts_comparison_fields() -> None:
    connector = PureConnector()
    payload = {
        "items": [
            {
                "doi": "10.1000/test-doi",
                "uuid": "pure-123",
                "title": "Pure Test Output",
                "hostPublicationTitle": "Journal of Testing",
                "contributors": [
                    {
                        "name": "Ada Lovelace",
                        "orcid": "https://orcid.org/0000-0002-1825-0097",
                        "affiliations": [{"name": "Analytical Engine Institute"}],
                    }
                ],
            }
        ]
    }

    result = connector.parse_payload(payload, "10.1000/test-doi")

    assert result.status == "success"
    assert result.publication is not None
    assert result.publication.title is not None
    assert len(result.authors) == 1
    assert result.authors[0].full_name == "Ada Lovelace"
    assert any(identifier.type == "orcid" for identifier in result.authors[0].identifiers)
    assert any(identifier.type == "pure_id" for identifier in result.identifiers)
    assert result.organizations


def test_pure_url_candidates_include_ws_api_path() -> None:
    candidates = _build_url_candidates("https://staging.research-portal.uu.nl/")
    assert candidates[0].endswith("/ws/api/research-outputs")
    assert "https://staging.research-portal.uu.nl/research-outputs" in candidates


def test_build_search_url_for_research_outputs_path() -> None:
    assert _build_search_url("https://example.org/ws/api/research-outputs") == "https://example.org/ws/api/research-outputs/search"
    assert _build_search_url("https://example.org/ws/api") is None


def test_payload_has_records_detects_non_empty_items() -> None:
    assert _payload_has_records({"items": [{"title": "x"}]}) is True
    assert _payload_has_records({"items": []}) is False


@pytest.mark.asyncio
async def test_fetch_first_payload_skips_empty_and_uses_fallback_query() -> None:
    class _Response:
        def __init__(self, status_code: int, body: dict):
            self.status_code = status_code
            self._body = body

        def json(self) -> dict:
            return self._body

    class _Client:
        def __init__(self) -> None:
            self.calls = 0

        async def post(self, url, headers=None, json=None, follow_redirects=True):  # noqa: ANN001
            return _Response(200, {"count": 0, "items": []})

        async def get(self, url, headers=None, params=None, follow_redirects=True):  # noqa: ANN001
            self.calls += 1
            if self.calls == 1:
                return _Response(200, {"count": 0, "items": []})
            return _Response(200, {"count": 1, "items": [{"title": "Recovered"}]})

    client = _Client()
    payload, auth_failed = await _fetch_first_payload(
        "https://example.org/ws/api",
        "10.5194/egusphere-egu26-5111",
        client,
        headers={"api-key": "test"},
    )

    assert auth_failed is False
    assert payload.get("count") == 1
    assert len(payload.get("items", [])) == 1
    assert client.calls >= 2


@pytest.mark.asyncio
async def test_fetch_first_payload_skips_non_json_response_and_continues() -> None:
    class _Response:
        def __init__(self, status_code: int, body: dict | None = None, json_error: bool = False):
            self.status_code = status_code
            self._body = body or {}
            self._json_error = json_error

        def json(self) -> dict:
            if self._json_error:
                raise ValueError("invalid json")
            return self._body

    class _Client:
        def __init__(self) -> None:
            self.calls = 0

        async def post(self, url, headers=None, json=None, follow_redirects=True):  # noqa: ANN001
            return _Response(200, {"count": 0, "items": []})

        async def get(self, url, headers=None, params=None, follow_redirects=True):  # noqa: ANN001
            self.calls += 1
            if self.calls == 1:
                return _Response(200, json_error=True)
            return _Response(200, {"items": [{"title": "From fallback"}]})

    payload, auth_failed = await _fetch_first_payload(
        "https://example.org/ws/api",
        "10.1000/test-doi",
        _Client(),
        headers={"api-key": "test"},
    )

    assert auth_failed is False
    assert len(payload.get("items", [])) == 1


def test_record_contains_doi_checks_nested_values() -> None:
    record = {
        "title": {"value": "Example"},
        "electronicVersions": [{"doi": "10.5194/egusphere-egu26-5111"}],
    }
    assert _record_contains_doi(record, "10.5194/egusphere-egu26-5111") is True


def test_extract_doi_value_normalizes_urls() -> None:
    assert _extract_doi_value("https://doi.org/10.5194/egusphere-egu26-5111") == "10.5194/egusphere-egu26-5111"
    assert _extract_doi_value("DOI:10.5194/egusphere-egu26-5111.") == "10.5194/egusphere-egu26-5111"


@pytest.mark.asyncio
async def test_fetch_by_bounded_doi_scan_returns_single_matched_record() -> None:
    class _Response:
        def __init__(self, status_code: int, body: dict):
            self.status_code = status_code
            self._body = body

        def json(self) -> dict:
            return self._body

    class _Client:
        async def get(self, url, headers=None, params=None, follow_redirects=True):  # noqa: ANN001
            return _Response(
                200,
                {
                    "count": 2,
                    "items": [
                        {"title": {"value": "Other"}},
                        {"title": {"value": "Match"}, "identifiers": [{"value": "https://doi.org/10.5194/egusphere-egu26-5111"}]},
                    ],
                },
            )

    payload = await _fetch_by_bounded_doi_scan(
        "https://example.org/ws/api/research-outputs",
        "10.5194/egusphere-egu26-5111",
        _Client(),
        {"api-key": "test"},
    )
    assert payload is not None
    assert len(payload.get("items", [])) == 1
