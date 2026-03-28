import pytest

from app.utils.doi import normalize_doi


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("10.1000/ABC.123", "10.1000/abc.123"),
        ("https://doi.org/10.5555/XYZ", "10.5555/xyz"),
        ("doi:10.1016/j.cell.2020.01.001", "10.1016/j.cell.2020.01.001"),
    ],
)
def test_normalize_doi(raw: str, expected: str) -> None:
    assert normalize_doi(raw) == expected


def test_normalize_doi_invalid() -> None:
    with pytest.raises(ValueError):
        normalize_doi("not-a-doi")

