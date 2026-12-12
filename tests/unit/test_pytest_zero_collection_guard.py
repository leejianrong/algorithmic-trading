"""ALG-60: naming a marker-deselected file must fail loudly, not pass with 0 tests."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_TARGET = "tests/integration/test_alpaca_contract.py"


def _pytest(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", *args],
        cwd=_ROOT,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def test_naming_an_integration_file_without_a_marker_is_an_error() -> None:
    result = _pytest(_TARGET, "-q")
    assert result.returncode != 0
    assert "deselected by the default marker filter" in result.stdout + result.stderr


def test_an_explicit_marker_still_selects_it() -> None:
    result = _pytest("-m", "integration", _TARGET, "-q")
    assert "deselected by the default marker filter" not in result.stdout + result.stderr
