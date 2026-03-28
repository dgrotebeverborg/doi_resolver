from app.models.domain import FullTextCandidate, SourceResult
from app.services.fulltext import aggregate_full_text_data


def test_fulltext_aggregation_dedupes_and_ranks_best_candidate() -> None:
    source_results = [
        SourceResult(
            source="unpaywall",
            source_category="comparison",
            status="success",
            full_text_candidates=[
                FullTextCandidate(
                    id="u1",
                    source="unpaywall",
                    url="https://example.org/paper.pdf",
                    link_type="pdf",
                    format="pdf",
                    access_status="open",
                ),
                FullTextCandidate(
                    id="u2",
                    source="unpaywall",
                    url="https://example.org/landing",
                    link_type="landing_page",
                    access_status="likely_open",
                ),
            ],
        ),
        SourceResult(
            source="crossref",
            source_category="comparison",
            status="success",
            full_text_candidates=[
                FullTextCandidate(
                    id="c1",
                    source="crossref",
                    url="https://example.org/paper.pdf",
                    link_type="pdf",
                    format="pdf",
                    access_status="unknown",
                )
            ],
        ),
    ]

    section = aggregate_full_text_data(source_results, selected_fulltext_sources=["unpaywall", "crossref"])

    assert section.summary.has_any_full_text_candidate is True
    assert section.summary.candidate_count == 2
    assert section.summary.best_candidate is not None
    assert section.summary.best_candidate.url == "https://example.org/paper.pdf"
    assert section.summary.best_candidate.access_status == "open"
    assert len(section.candidates) == 2
