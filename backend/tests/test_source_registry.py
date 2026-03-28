from app.core.config import Settings
from app.sources.registry import get_default_source_ids, get_source_definitions


def test_source_registry_contains_required_sources() -> None:
    definitions = get_source_definitions()
    ids = {item.id for item in definitions}
    assert {
        "crossref",
        "openalex",
        "unpaywall",
        "datacite",
        "europepmc",
        "orcid",
        "pure",
        "ror",
        "semantic_scholar",
        "opencitations",
        "core",
    }.issubset(ids)


def test_source_registry_has_four_categories() -> None:
    definitions = get_source_definitions()
    by_id = {item.id: item for item in definitions}
    assert by_id["crossref"].category.value == "comparison"
    assert by_id["pure"].category.value == "comparison"
    assert by_id["orcid"].category.value == "enrichment"
    assert by_id["semantic_scholar"].category.value == "citation"
    assert by_id["opencitations"].category.value == "citation"
    assert by_id["core"].category.value == "fulltext"


def test_source_registry_defaults_enable_all_sources() -> None:
    definitions = get_source_definitions()
    defaults = set(get_default_source_ids())
    assert defaults == {item.id for item in definitions if item.default_enabled}
    assert defaults


def test_source_registry_enables_pure_by_default_when_configured() -> None:
    definitions_without = {item.id: item for item in get_source_definitions(Settings(pure_base_url=None, pure_apikey=None))}
    definitions_with = {
        item.id: item
        for item in get_source_definitions(Settings(pure_base_url="https://pure.example/api", pure_apikey="token"))
    }
    assert definitions_without["pure"].default_enabled is False
    assert definitions_with["pure"].default_enabled is True
