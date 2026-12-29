"""A benchmark that entered late is reported unavailable, not as a number to discount (ALG-57)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any

import pytest

from trading import cli
from trading.cli import _idle_bars_before_entry, _max_idle_bars, _run_benchmark

START = datetime(2024, 1, 1, tzinfo=UTC)


def _bench(entered_at: int | None, total: int = 100) -> Any:
    curve = [
        SimpleNamespace(exposure=1.0 if entered_at is not None and i >= entered_at else 0.0)
        for i in range(total)
    ]
    return SimpleNamespace(equity_curve=curve, rejections=[])


@pytest.mark.parametrize(("entered_at", "idle"), [(0, 0), (1, 0), (2, 1), (7, 6), (None, 0)])
def test_idle_bars_count_only_those_past_the_first_fillable_bar(
    entered_at: int | None, idle: int
) -> None:
    assert _idle_bars_before_entry(_bench(entered_at)) == idle


def test_allowance_is_two_percent_of_the_span_but_never_below_two() -> None:
    assert _max_idle_bars(50) == 2
    assert _max_idle_bars(261) == 5
    assert _max_idle_bars(1_000) == 20


@pytest.fixture
def _fake_engine(monkeypatch: pytest.MonkeyPatch):  # type: ignore[no-untyped-def]
    def install(bench: Any) -> None:
        class _Engine:
            def __init__(self, *args: object, **kwargs: object) -> None: ...

            def run(self, *args: object, **kwargs: object) -> Any:
                return bench

        monkeypatch.setattr(cli, "Engine", _Engine)

    return install


def _call() -> object:
    return _run_benchmark(
        object(),  # type: ignore[arg-type]
        "buy_and_hold",
        ["AAA"],
        cash=1_000.0,
        start=START,
        end=START + timedelta(days=260),
        costs=None,
    )


def test_a_benchmark_that_entered_late_is_dropped_with_a_warning(  # type: ignore[no-untyped-def]
    _fake_engine, capsys: pytest.CaptureFixture[str]
) -> None:
    _fake_engine(_bench(entered_at=8, total=261))  # 7 idle bars, allowance 5
    assert _call() is None
    err = capsys.readouterr().err
    assert "sat in cash for the first 7 of 261 bars" in err


def test_a_benchmark_inside_the_allowance_is_kept_unchanged(  # type: ignore[no-untyped-def]
    _fake_engine, capsys: pytest.CaptureFixture[str]
) -> None:
    bench = _bench(entered_at=6, total=261)  # 5 idle bars, exactly the allowance
    _fake_engine(bench)
    assert _call() is bench
    assert capsys.readouterr().err == ""


def test_a_benchmark_that_entered_on_the_first_opportunity_is_kept(  # type: ignore[no-untyped-def]
    _fake_engine,
) -> None:
    bench = _bench(entered_at=1, total=261)
    _fake_engine(bench)
    assert _call() is bench
