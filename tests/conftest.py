"""Shared pytest hooks.

Zero-collection guard (ALG-60): ``addopts`` carries ``-m 'not integration ...'`` so the
fast gate stays offline. Naming an integration file directly then deselected every test
in it and pytest still exited 0 with "0 tests collected": a confidence-shaped silent
pass for a suite that never ran. When the run was pointed at explicit paths and the
marker filter left nothing, fail loudly and say how to run them.
"""

from __future__ import annotations

import pytest

_deselected = 0


def pytest_deselected(items: list[pytest.Item]) -> None:
    global _deselected
    _deselected += len(items)


def pytest_collection_finish(session: pytest.Session) -> None:
    config = session.config
    named_paths = bool(config.args) and config.args != [str(config.rootpath)]
    # `--collect-only` and `-k`/an explicit -m are the caller's own choice: leave them be.
    if (
        named_paths
        and not session.items
        and _deselected
        and not config.getoption("collectonly")
        and not config.getoption("keyword")
        and "-m" not in config.invocation_params.args
    ):
        raise pytest.UsageError(
            f"{_deselected} test(s) in {', '.join(config.args)} were deselected by the default "
            "marker filter (integration/e2e/network are off), so nothing would run. Re-run "
            "with an explicit -m, e.g. `pytest -m integration <path>` (see `make "
            "test-integration` / `make test-network`)."
        )
