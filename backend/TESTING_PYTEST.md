# Pytest Testing Scheme

This document defines the recommended test strategy for DOI Resolver as it exists today.

## Goals

- Keep local feedback fast.
- Isolate unstable external dependencies.
- Preserve confidence for resolver, merge, and PURE update workflows.
- Support pre-release and CI quality gates.

## Test Layers

### 1) Unit (`@pytest.mark.unit`)
Scope:
- pure parsing/normalization logic
- merge rules
- DOI normalization
- small helper logic

Rules:
- no real network calls
- deterministic inputs/outputs
- fast runtime

Examples:
- `test_pure_parser.py`
- parser tests for Crossref/OpenAlex/Unpaywall/DataCite/EuropePMC

### 2) Integration (`@pytest.mark.integration`)
Scope:
- resolver orchestration with mocked connectors
- source selection flow
- enrichment services
- citation/fulltext service composition
- PURE enrichment service behavior with mocked dependencies

Rules:
- may combine multiple modules
- should still avoid live external APIs unless explicitly marked `live_doi`

Examples:
- `test_resolver_service.py`
- `test_resolver_selected_sources.py`
- `test_pure_enrichment_service.py`

### 3) Contract (`@pytest.mark.contract`)
Scope:
- FastAPI route behavior and response structure
- expected HTTP status for invalid inputs

Examples:
- `test_api_routes.py`
- `test_sources_route.py`

### 4) Regression (`@pytest.mark.regression`)
Scope:
- snapshot-based expected behavior for representative DOI categories

Examples:
- `test_catalog_snapshots.py`

### 5) Live External (`@pytest.mark.live_doi`, `@pytest.mark.slow`)
Scope:
- real calls to scholarly APIs for catalog DOIs

Rules:
- opt-in only
- not required in default local run
- expected to be flaky due to provider limits/availability

Examples:
- `test_catalog_live.py`

### 6) PURE Write (`@pytest.mark.pure_write`)
Scope:
- tests that perform real write operations against a live PURE environment

Rules:
- opt-in only
- isolated environment required
- should target dedicated test records

Note:
- no `pure_write` tests are enabled by default right now; add only when safe dedicated PURE test data is available.

## Default Skip Policy

`tests/conftest.py` enforces safe defaults:

- `live_doi` skipped unless:
  - `--run-live-doi` or `RUN_LIVE_DOI_TESTS=1`
- `pure_write` skipped unless:
  - `--run-pure-write` or `RUN_PURE_WRITE_TESTS=1`
- `slow` skipped unless:
  - `--run-slow` or `RUN_SLOW_TESTS=1`

## Marker Reference

Defined in `backend/pyproject.toml`:

- `unit`
- `integration`
- `contract`
- `regression`
- `pure`
- `pure_write`
- `slow`
- `live_doi`

`--strict-markers` is enabled, so new markers must be registered first.

## Recommended Commands

### Fast local check (default)
```bash
cd backend
../.venv/bin/python -m pytest
```

### Run only core unit + contract
```bash
cd backend
../.venv/bin/python -m pytest -m "unit or contract"
```

### Run integration without live APIs
```bash
cd backend
../.venv/bin/python -m pytest -m "integration and not live_doi and not pure_write"
```

### Run regression snapshots
```bash
cd backend
../.venv/bin/python -m pytest -m regression
```

### Run live DOI suite (minimal catalog)
```bash
cd backend
RUN_LIVE_DOI_TESTS=1 ../.venv/bin/python -m pytest -m live_doi --run-live-doi
```

### Run live DOI suite (full catalog)
```bash
cd backend
RUN_LIVE_DOI_TESTS=1 LIVE_DOI_SET=all ../.venv/bin/python -m pytest -m live_doi --run-live-doi
```

### Run PURE-only tests (no live writes)
```bash
cd backend
../.venv/bin/python -m pytest -m pure
```

## Suggested Quality Gates

### PR gate
- `pytest -m "not live_doi and not pure_write"`

### Nightly gate
- `pytest` default suite
- optional `live_doi` minimal set with retry policy at CI level

### Release gate
1. `pytest -m "not live_doi and not pure_write"`
2. `pytest -m regression`
3. optional `live_doi` full set
4. manual DOI spot-check for PURE update and PDF attach on test records

## Test Data Guidance

- Keep parser tests on static fixture payloads.
- Use DOI catalog categories to maintain broad behavior coverage.
- For PURE writes, use dedicated disposable test records only.
- Never run destructive write tests against production PURE.

