"""`paper --once` tolerates one bad symbol, like backtest does (ADR-0032, ALG-33)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest
from typer.testing import CliRunner

import trading.cli as cli
from trading.cli import app
from trading.data.synthetic import SyntheticAdapter
from trading.types import Bar

runner = CliRunner()


class _FlakyAdapter(SyntheticAdapter):
    def get_bars(self, symbol: str, start: datetime, end: datetime, **kw: object) -> list[Bar]:
        if symbol.startswith("BAD"):
            raise RuntimeError("provider exploded")
        return super().get_bars(symbol, start, end, **kw)  # type: ignore[arg-type]


def _run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, symbols: str):  # type: ignore[no-untyped-def]
    monkeypatch.setattr(cli, "_make_adapter", lambda *a, **k: _FlakyAdapter(seed=5))
    return runner.invoke(
        app,
        [
            "paper",
            "--strategy",
            "sma_crossover",
            "--symbols",
            symbols,
            "--source",
            "synthetic",
            "--out",
            str(tmp_path),
            "--from",
            "2021-01-01",
            "--to",
            "2021-12-31",
        ],
    )


def test_one_bad_symbol_is_reported_not_fatal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    result = _run(tmp_path, monkeypatch, "AAA,BAD1,BBB")
    assert result.exit_code == 0, result.output
    assert "BAD1" in result.output
    assert "reduced universe" in result.output


def test_all_bad_is_a_clean_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    result = _run(tmp_path, monkeypatch, "BAD1,BAD2")
    assert result.exit_code == 2
    assert "no requested symbol produced any bars" in result.output
