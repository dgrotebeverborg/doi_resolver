import re


DOI_PATTERN = re.compile(r"10\.\d{4,9}/\S+", re.IGNORECASE)


def normalize_doi(raw_doi: str) -> str:
    candidate = raw_doi.strip()
    candidate = re.sub(r"^https?://(dx\.)?doi\.org/", "", candidate, flags=re.IGNORECASE)
    candidate = re.sub(r"^doi:\s*", "", candidate, flags=re.IGNORECASE)
    candidate = candidate.strip()

    match = DOI_PATTERN.search(candidate)
    if not match:
        raise ValueError(f"Invalid DOI: {raw_doi}")

    normalized = match.group(0).strip().rstrip(".")
    return normalized.lower()

