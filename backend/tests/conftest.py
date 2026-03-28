from __future__ import annotations

import os

import pytest


def _truthy(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "on"}


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--run-live-doi",
        action="store_true",
        default=False,
        help="Run tests marked live_doi (calls external scholarly APIs).",
    )
    parser.addoption(
        "--run-pure-write",
        action="store_true",
        default=False,
        help="Run tests marked pure_write (writes to PURE and should be opt-in).",
    )
    parser.addoption(
        "--run-slow",
        action="store_true",
        default=False,
        help="Run tests marked slow.",
    )


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    run_live = config.getoption("--run-live-doi") or _truthy(os.getenv("RUN_LIVE_DOI_TESTS"))
    run_pure_write = config.getoption("--run-pure-write") or _truthy(os.getenv("RUN_PURE_WRITE_TESTS"))
    run_slow = config.getoption("--run-slow") or _truthy(os.getenv("RUN_SLOW_TESTS"))

    skip_live = pytest.mark.skip(reason="live_doi test skipped (use --run-live-doi or RUN_LIVE_DOI_TESTS=1).")
    skip_pure_write = pytest.mark.skip(reason="pure_write test skipped (use --run-pure-write or RUN_PURE_WRITE_TESTS=1).")
    skip_slow = pytest.mark.skip(reason="slow test skipped (use --run-slow or RUN_SLOW_TESTS=1).")

    for item in items:
        if "live_doi" in item.keywords and not run_live:
            item.add_marker(skip_live)
        if "pure_write" in item.keywords and not run_pure_write:
            item.add_marker(skip_pure_write)
        if "slow" in item.keywords and not run_slow:
            item.add_marker(skip_slow)
