"""Offline tests for the buying-power check in scripts/paper_preflight.py (ALG-113)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

path = Path(__file__).resolve().parents[2] / "scripts" / "paper_preflight.py"
_spec = importlib.util.spec_from_file_location("paper_preflight", path)
assert _spec is not None and _spec.loader is not None
paper_preflight = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = paper_preflight
_spec.loader.exec_module(paper_preflight)


def test_a_cash_account_passes() -> None:
    assert paper_preflight.buying_power_check(1.0, False).status == "PASS"


def test_a_margin_account_fails() -> None:
    check = paper_preflight.buying_power_check(2.0, False)
    assert check.status == "FAIL"
    assert "multiplier 2" in check.detail


def test_shorting_enabled_fails_even_without_margin() -> None:
    assert paper_preflight.buying_power_check(1.0, True).status == "FAIL"
