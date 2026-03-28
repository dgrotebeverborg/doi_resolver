# DOI Resolver Manual Validation Flows

Use DOIs from [test_dois.md](/home/david/PycharmProjects/doi_resolver/test_dois.md) for end-to-end checks.

## Preconditions
- Backend running on `http://127.0.0.1:8011`
- Frontend running on `http://127.0.0.1:4173`
- `UNPAYWALL_EMAIL` set in `backend/.env`

## Common steps for each DOI
1. Paste DOI (or DOI URL) into the search panel.
2. Click `Resolve`.
3. Verify:
- no frontend crash
- summary renders
- sources tab shows each source status (`success`, `partial`, or `failed`)
- comparison tab renders all fields
- warnings/conflicts panel appears when relevant

## Category flows

### 1. Standard journal article
- DOI: `10.1038/nature12373`
- Validate:
- title/journal/year are populated
- authors and identifiers tabs are non-empty
- at least one source succeeds

### 2. Biomedical article
- DOI: `10.1093/nar/gkab1014`
- Validate:
- PMID/PMCID appears if available
- affiliations/organizations are shown
- source provenance is visible in authors/organizations tabs

### 3. Software/dataset
- DOI: `10.5281/zenodo.3727209`
- Validate:
- publication type shows non-article value (`software` or `dataset`)
- metadata still merges and comparison tab does not break

### 4. Versioned dataset
- DOI: `10.11578/dc.20190911.1`
- Validate:
- record resolves without parse errors
- identifiers and provenance are preserved

### 5. Preprint
- DOI: `10.48550/arXiv.1706.03762`
- Validate:
- preprint-like type appears
- source differences are visible in comparison

### 6. Retraction/status-change example
- DOI: `10.1016/S0140-6736(20)31180-6`
- Validate:
- conflicts or close matches are shown where sources disagree
- warning/conflict panel appears

### 7. Modern OA article
- DOI: `10.1038/s41598-021-96049-5`
- Validate:
- OA status/url appears in summary/overview when available
- unpaywall source contributes metadata or clear warning/error type

### 8. Publisher schema variation
- DOI: `10.1002/smll.201703838`
- Validate:
- resolver handles schema differences
- authors and organizations remain readable and grouped

## Failure-path checks
1. Submit invalid DOI (`not-a-doi`) and verify 400-style error message.
2. Temporarily set bad `UNPAYWALL_EMAIL` and verify Unpaywall is `skipped` with clear guidance.
3. Disable one source in `.env` (`ENABLED_SOURCES`) and verify partial results still render.

