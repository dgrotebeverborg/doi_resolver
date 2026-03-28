from app.connectors.unpaywall import UnpaywallConnector


def test_unpaywall_parse_payload_handles_author_objects() -> None:
    connector = UnpaywallConnector()
    payload = {
        "doi": "10.5194/egusphere-egu26-5111",
        "doi_url": "https://doi.org/10.5194/egusphere-egu26-5111",
        "title": "Flow dynamics",
        "journal_name": "EGUsphere",
        "year": 2026,
        "genre": "posted-content",
        "z_authors": [
            {"given": "Ada", "family": "Lovelace"},
            {"name": "Grace Hopper"},
            "Alan Turing",
            {"raw_author_name": "Katherine Johnson"},
        ],
        "pmid": 123456,
        "pmcid": "PMC123456",
        "best_oa_location": {
            "url_for_pdf": "https://repo.example/article.pdf",
            "url_for_landing_page": "https://repo.example/article",
            "host_type": "repository",
            "version": "publishedVersion",
            "license": "cc-by",
        },
        "oa_locations": [
            {
                "url_for_pdf": "https://repo.example/article.pdf",
                "url_for_landing_page": "https://repo.example/article",
                "host_type": "repository",
            }
        ],
    }

    result = connector.parse_payload(payload)

    assert result.status == "success"
    assert len(result.authors) == 4
    assert result.authors[0].full_name == "Ada Lovelace"
    assert any(identifier.type == "pmid" for identifier in result.identifiers)
    assert any(identifier.type == "pmcid" for identifier in result.identifiers)
    assert len(result.full_text_candidates) == 2
    assert any(candidate.link_type == "pdf" for candidate in result.full_text_candidates)


def test_unpaywall_derives_pmc_pdf_candidate_from_landing_url() -> None:
    connector = UnpaywallConnector()
    payload = {
        "doi": "10.1000/test",
        "best_oa_location": {
            "url_for_landing_page": "https://www.ncbi.nlm.nih.gov/pmc/articles/PMC8893634",
            "host_type": "repository",
        },
        "oa_locations": [],
    }

    result = connector.parse_payload(payload)

    assert any(
        candidate.url == "https://www.ncbi.nlm.nih.gov/pmc/articles/PMC8893634/pdf/" and candidate.link_type == "pdf"
        for candidate in result.full_text_candidates
    )


def test_unpaywall_derives_pmc_pdf_candidate_from_numeric_pmc_path() -> None:
    connector = UnpaywallConnector()
    payload = {
        "doi": "10.1000/test",
        "best_oa_location": {
            "url_for_landing_page": "https://www.ncbi.nlm.nih.gov/pmc/articles/8893634",
            "host_type": "repository",
        },
        "oa_locations": [],
    }

    result = connector.parse_payload(payload)

    assert any(
        candidate.url == "https://www.ncbi.nlm.nih.gov/pmc/articles/8893634/pdf/" and candidate.link_type == "pdf"
        for candidate in result.full_text_candidates
    )
