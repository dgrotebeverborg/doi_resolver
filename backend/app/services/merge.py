from __future__ import annotations

from collections import Counter, defaultdict
from difflib import SequenceMatcher
import re

from app.core.config import Settings
from app.models.domain import (
    ComparisonField,
    ComparisonResult,
    Identifier,
    Organization,
    Person,
    ProvenanceEntry,
    Publication,
    RelatedIdentifier,
    SourceResult,
)

PUBLICATION_FIELDS = [
    "title",
    "journal",
    "publisher",
    "published_year",
    "published_date",
    "publication_type",
    "volume",
    "issue",
    "pages",
    "language",
    "abstract",
    "open_access_status",
    "open_access_url",
    "license",
    "record_status",
    "is_retracted",
    "reference_count",
    "cited_by_count",
    "url",
]
LIST_FIELDS = ["subjects", "keywords", "status_notes"]


def merge_source_results(
    source_results: list[SourceResult],
    settings: Settings,
    comparison_sources: set[str] | None = None,
) -> tuple[
    Publication | None,
    list[Person],
    list[Organization],
    list[Identifier],
    ComparisonResult,
]:
    successful = [result for result in source_results if result.status == "success"]
    if not successful:
        return None, [], [], [], ComparisonResult(fields=[])

    comparison_scope = [result for result in successful if not comparison_sources or result.source in comparison_sources]
    merged_publication, comparison = _merge_publication(comparison_scope or successful, settings)
    merged_authors = _merge_authors(successful)
    merged_organizations = _merge_organizations(successful)
    merged_identifiers = _merge_identifiers(successful)
    return merged_publication, merged_authors, merged_organizations, merged_identifiers, comparison


def _merge_publication(source_results: list[SourceResult], settings: Settings) -> tuple[Publication, ComparisonResult]:
    merged_values: dict[str, str | int | bool | None] = {}
    merged_lists: dict[str, list[str]] = {}
    provenance_map: dict[str, list[ProvenanceEntry]] = defaultdict(list)
    comparison_fields: list[ComparisonField] = []

    for field in PUBLICATION_FIELDS:
        values_by_source: dict[str, str | int | bool | None] = {}
        for result in source_results:
            values_by_source[result.source] = getattr(result.publication, field) if result.publication else None

        non_empty_values = [value for value in values_by_source.values() if _value_is_present(value)]
        normalized_values = {_normalize_value(value) for value in non_empty_values}

        if not non_empty_values:
            status = "missing"
            merged_value = None
        elif len(normalized_values) == 1:
            status = "exact_match"
            merged_value = non_empty_values[0]
        elif _is_close_match_set(non_empty_values):
            status = "close_match"
            merged_value = _choose_value(values_by_source, settings)
        else:
            status = "conflict"
            merged_value = _choose_value(values_by_source, settings)

        merged_values[field] = merged_value
        comparison_fields.append(
            ComparisonField(
                field=field,
                status=status,
                merged_value=merged_value,
                values_by_source=values_by_source,
            )
        )

        for result in source_results:
            value = values_by_source.get(result.source)
            if _value_is_present(value):
                provenance_map[field].append(ProvenanceEntry(source=result.source, field=field, value=str(value)))

    for list_field in LIST_FIELDS:
        values_by_source: dict[str, str | int | bool | None] = {}
        merged = []
        for result in source_results:
            values = getattr(result.publication, list_field) if result.publication else []
            cleaned_values = [str(value).strip() for value in values if str(value).strip()]
            merged.extend(cleaned_values)
            values_by_source[result.source] = ", ".join(cleaned_values) if cleaned_values else None
            for value in cleaned_values:
                provenance_map[list_field].append(ProvenanceEntry(source=result.source, field=list_field, value=value))

        merged_lists[list_field] = sorted({value for value in merged})
        non_empty_values = [value for value in values_by_source.values() if _value_is_present(value)]
        normalized_values = {_normalize_value(value) for value in non_empty_values}
        if not non_empty_values:
            status = "missing"
            merged_value = None
        elif len(normalized_values) == 1:
            status = "exact_match"
            merged_value = non_empty_values[0]
        else:
            status = "conflict"
            merged_value = ", ".join(merged_lists[list_field])

        comparison_fields.append(
            ComparisonField(
                field=list_field,
                status=status,
                merged_value=merged_value,
                values_by_source=values_by_source,
            )
        )

    publication = Publication(
        title=_cast_string(merged_values["title"]),
        journal=_cast_string(merged_values["journal"]),
        publisher=_cast_string(merged_values["publisher"]),
        published_year=_cast_int(merged_values["published_year"]),
        published_date=_cast_string(merged_values["published_date"]),
        publication_type=_cast_string(merged_values["publication_type"]),
        volume=_cast_string(merged_values["volume"]),
        issue=_cast_string(merged_values["issue"]),
        pages=_cast_string(merged_values["pages"]),
        language=_cast_string(merged_values["language"]),
        abstract=_cast_string(merged_values["abstract"]),
        open_access_status=_cast_string(merged_values["open_access_status"]),
        open_access_url=_cast_string(merged_values["open_access_url"]),
        license=_cast_string(merged_values["license"]),
        record_status=_cast_string(merged_values["record_status"]),
        is_retracted=_cast_bool(merged_values["is_retracted"]),
        status_notes=merged_lists.get("status_notes", []),
        reference_count=_cast_int(merged_values["reference_count"]),
        cited_by_count=_cast_int(merged_values["cited_by_count"]),
        subjects=merged_lists.get("subjects", []),
        keywords=merged_lists.get("keywords", []),
        related_identifiers=[],
        url=_cast_string(merged_values["url"]),
        provenance=[entry for entries in provenance_map.values() for entry in entries],
    )
    publication.related_identifiers = _merge_related_identifiers(source_results)
    return publication, ComparisonResult(fields=comparison_fields)


def _merge_authors(source_results: list[SourceResult]) -> list[Person]:
    grouped: list[Person] = []
    by_orcid: dict[str, Person] = {}
    by_name: dict[str, Person] = {}
    by_signature: dict[str, Person] = {}

    for result in source_results:
        for author in result.authors:
            orcid = _author_orcid(author)
            name_key = _normalized_author_name(author.full_name)
            signature_key = _author_name_signature(author.full_name)

            existing = None
            if orcid and orcid in by_orcid:
                existing = by_orcid[orcid]
            elif name_key and name_key in by_name:
                existing = by_name[name_key]
            elif signature_key and signature_key in by_signature:
                existing = by_signature[signature_key]

            if not existing:
                created = author.model_copy(deep=True)
                created.name_variants = [created.full_name]
                grouped.append(created)
                if orcid:
                    by_orcid[orcid] = created
                if name_key:
                    by_name[name_key] = created
                if signature_key:
                    by_signature[signature_key] = created
                continue

            existing.affiliations = sorted({*existing.affiliations, *author.affiliations})
            existing.identifiers = _dedupe_identifiers([*existing.identifiers, *author.identifiers])
            existing.provenance.extend(author.provenance)
            existing.name_variants = sorted({*existing.name_variants, existing.full_name, author.full_name})
            if not existing.given_name and author.given_name:
                existing.given_name = author.given_name
            if not existing.family_name and author.family_name:
                existing.family_name = author.family_name
            if orcid and existing.full_name != author.full_name:
                existing.normalization_notes = sorted(
                    {
                        *existing.normalization_notes,
                        "Merged name variants using shared ORCID identifier.",
                    }
                )
            elif signature_key and existing.full_name != author.full_name:
                existing.normalization_notes = sorted(
                    {
                        *existing.normalization_notes,
                        "Merged likely person variants using normalized name signature.",
                    }
                )
            if orcid:
                by_orcid[orcid] = existing
            if name_key:
                by_name[name_key] = existing
            if signature_key:
                by_signature[signature_key] = existing
        for merged_author in grouped:
            if not merged_author.name_variants:
                merged_author.name_variants = [merged_author.full_name]
    return grouped


def _merge_organizations(source_results: list[SourceResult]) -> list[Organization]:
    grouped: list[Organization] = []
    by_ror: dict[str, Organization] = {}
    for result in source_results:
        for org in result.organizations:
            existing = _find_matching_organization(org, grouped, by_ror)
            if not existing:
                created = org.model_copy(deep=True)
                created.name_variants = [created.name]
                grouped.append(created)
                ror = _organization_ror(created)
                if ror:
                    by_ror[ror] = created
                continue

            existing.identifiers = _dedupe_identifiers([*existing.identifiers, *org.identifiers])
            existing.provenance.extend(org.provenance)
            existing.name_variants = sorted({*existing.name_variants, existing.name, org.name})
            if not existing.country and org.country:
                existing.country = org.country
            if _organization_ror(existing):
                by_ror[_organization_ror(existing)] = existing
            elif _normalized_org_name(existing.name) != _normalized_org_name(org.name):
                existing.normalization_notes = sorted(
                    {
                        *existing.normalization_notes,
                        "Merged likely organization variants using normalized/fuzzy name matching.",
                    }
                )

    _link_authors_to_organizations(source_results, grouped)
    for merged_org in grouped:
        if not merged_org.name_variants:
            merged_org.name_variants = [merged_org.name]
    return grouped


def _merge_identifiers(source_results: list[SourceResult]) -> list[Identifier]:
    identifiers: list[Identifier] = []
    for result in source_results:
        identifiers.extend(result.identifiers)
        for author in result.authors:
            identifiers.extend(author.identifiers)
        for org in result.organizations:
            identifiers.extend(org.identifiers)
    return _dedupe_identifiers(identifiers)


def _choose_value(values_by_source: dict[str, str | int | bool | None], settings: Settings) -> str | int | bool | None:
    non_empty = [value for value in values_by_source.values() if _value_is_present(value)]
    if not non_empty:
        return None
    counts = Counter(_normalize_value(value) for value in non_empty)
    highest_count = max(counts.values())
    top_normalized = {value for value, count in counts.items() if count == highest_count}
    if len(top_normalized) == 1:
        target = next(iter(top_normalized))
        for source, value in values_by_source.items():
            if value is not None and _normalize_value(value) == target:
                return value

    for source in settings.source_priority:
        value = values_by_source.get(source)
        if _value_is_present(value):
            return value
    return non_empty[0]


def _dedupe_identifiers(items: list[Identifier]) -> list[Identifier]:
    grouped: dict[tuple[str, str], Identifier] = {}
    for item in items:
        key = (item.type.lower(), item.value.lower())
        existing = grouped.get(key)
        if not existing:
            grouped[key] = item.model_copy(deep=True)
            continue
        existing.provenance.extend(item.provenance)
        if not existing.url and item.url:
            existing.url = item.url
    return list(grouped.values())


def _author_orcid(author: Person) -> str | None:
    for identifier in author.identifiers:
        if identifier.type.lower() == "orcid" and identifier.value.strip():
            return identifier.value.strip().lower()
    return None


def _normalized_author_name(name: str) -> str:
    return " ".join(name.strip().lower().split())


def _author_name_signature(name: str) -> str:
    cleaned = re.sub(r"[^\w\s-]", " ", name.lower())
    tokens = [token for token in cleaned.split() if token]
    title_tokens = {"dr", "doctor", "prof", "professor", "mr", "mrs", "ms"}
    filtered = [token for token in tokens if token not in title_tokens]
    if not filtered:
        return ""
    if len(filtered) == 1:
        return filtered[0]
    return " ".join(sorted(filtered))


def _organization_ror(org: Organization) -> str | None:
    for identifier in org.identifiers:
        if identifier.type.lower() == "ror" and identifier.value.strip():
            return identifier.value.strip().lower()
    return None


def _find_matching_organization(
    candidate: Organization,
    grouped: list[Organization],
    by_ror: dict[str, Organization],
) -> Organization | None:
    candidate_ror = _organization_ror(candidate)
    if candidate_ror and candidate_ror in by_ror:
        return by_ror[candidate_ror]

    candidate_norm = _normalized_org_name(candidate.name)
    for existing in grouped:
        if _normalized_org_name(existing.name) == candidate_norm:
            return existing
        if _is_likely_same_organization(existing.name, candidate.name):
            return existing
    return None


def _link_authors_to_organizations(source_results: list[SourceResult], organizations: list[Organization]) -> None:
    author_names = _author_name_set(source_results)
    for organization in organizations:
        org_norm_names = {_normalized_org_name(name) for name in [organization.name, *organization.name_variants]}
        linked = []
        for author_name, affiliations in author_names.items():
            aff_norms = {_normalized_org_name(aff) for aff in affiliations}
            if org_norm_names.intersection(aff_norms):
                linked.append(author_name)
                continue
            if any(_is_likely_same_organization(aff, organization.name) for aff in affiliations):
                linked.append(author_name)
        organization.linked_authors = sorted(set(linked))


def _author_name_set(source_results: list[SourceResult]) -> dict[str, list[str]]:
    names: dict[str, list[str]] = defaultdict(list)
    for result in source_results:
        for author in result.authors:
            names[author.full_name].extend(author.affiliations)
    return names


def _normalized_org_name(name: str) -> str:
    lowered = name.lower()
    lowered = re.sub(r"[^\w\s]", " ", lowered)
    lowered = re.sub(r"\b(univ|university|institute|center|centre|department|dept|school|college)\b", " ", lowered)
    lowered = re.sub(r"\s+", " ", lowered).strip()
    return lowered


def _is_likely_same_organization(left: str, right: str) -> bool:
    left_norm = _normalized_org_name(left)
    right_norm = _normalized_org_name(right)
    if not left_norm or not right_norm:
        return False
    if left_norm == right_norm:
        return True
    if left_norm in right_norm or right_norm in left_norm:
        return True
    left_acronym = _org_acronym_raw(left)
    right_acronym = _org_acronym_raw(right)
    if left_acronym == right_norm or right_acronym == left_norm:
        return True
    if left_acronym and right_acronym and left_acronym == right_acronym:
        return True
    similarity = SequenceMatcher(None, left_norm, right_norm).ratio()
    return similarity >= 0.88


def _org_acronym_raw(name: str) -> str:
    cleaned = re.sub(r"[^\w\s]", " ", name.lower())
    words = [word for word in cleaned.split() if word]
    if len(words) < 2:
        return words[0] if words else ""
    return "".join(word[0] for word in words)


def _normalize_value(value: str | int | bool | None) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    return " ".join(str(value).split()).strip().lower()


def _is_close_match_set(values: list[str | int | bool]) -> bool:
    string_values = [str(value) for value in values if isinstance(value, (str, int, bool))]
    if len(string_values) < 2:
        return False
    normalized = [_normalize_value(value) for value in string_values]
    for index, left in enumerate(normalized):
        for right in normalized[index + 1 :]:
            if not left or not right:
                continue
            if left == right:
                continue
            if SequenceMatcher(None, left, right).ratio() < 0.92:
                return False
    return True


def _cast_string(value: str | int | bool | None) -> str | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _cast_int(value: str | int | bool | None) -> int | None:
    if value is None:
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, bool):
        return int(value)
    try:
        return int(value)
    except ValueError:
        return None


def _cast_bool(value: str | int | bool | None) -> bool | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return value != 0
    lowered = str(value).strip().lower()
    if lowered in {"true", "1", "yes"}:
        return True
    if lowered in {"false", "0", "no"}:
        return False
    return None


def _value_is_present(value: str | int | bool | None) -> bool:
    if value is None:
        return False
    if isinstance(value, bool):
        return True
    return bool(str(value).strip())


def _merge_related_identifiers(source_results: list[SourceResult]) -> list[RelatedIdentifier]:
    merged: dict[tuple[str, str, str], RelatedIdentifier] = {}
    for result in source_results:
        if not result.publication:
            continue
        for related in result.publication.related_identifiers:
            key = (related.relation_type.lower(), related.identifier_type.lower(), related.value.lower())
            existing = merged.get(key)
            if not existing:
                merged[key] = related.model_copy(deep=True)
                continue
            existing.provenance.extend(related.provenance)
            if not existing.url and related.url:
                existing.url = related.url
    return list(merged.values())
