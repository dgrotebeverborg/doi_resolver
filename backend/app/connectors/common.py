from app.models.domain import Identifier, ProvenanceEntry


def provenance(source: str, field: str, value: str | None = None, note: str | None = None) -> ProvenanceEntry:
    return ProvenanceEntry(source=source, field=field, value=value, note=note)


def make_identifier(source: str, identifier_type: str, value: str, field: str, url: str | None = None) -> Identifier:
    return Identifier(type=identifier_type, value=value, url=url, provenance=[provenance(source, field, value=value)])

