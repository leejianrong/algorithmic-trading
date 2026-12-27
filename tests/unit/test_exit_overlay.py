"""ExitOverlay: ATR stop/target, trailing stop, time exit, re-entry block (ALG-122, ADR-0092)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from trading.broker import SimulatedBroker
from trading.data.fake import FakeAdapter
from trading.engine import Engine
from trading.strategies import get_strategy
from trading.strategies.exit_overlay import ExitOverlay, FilterWithExits
from trading.types import Bar, Portfolio, Position, TargetWeight

BASE = datetime(2024, 1, 1, tzinfo=UTC)


def _bar(i: int, close: float, spread: float = 1.0, symbol: str = "X") -> Bar:
    return Bar(
        symbol, BASE + timedelta(days=i), close, close + spread, close - spread, close, 1_000
    )


class _Always:
    """Inner strategy: say 'long' for X on every bar (a stateless signal)."""

    def __init__(self, weight: float = 0.9) -> None:
        self.weight = weight

    def on_bar(self, ts, bars, context):  # type: ignore[no-untyped-def]
        return [TargetWeight(s, self.weight) for s in bars]


class _Ctx:
    def __init__(self, hist: list[Bar], qty: float, avg: float) -> None:
        self._h = hist
        positions = {"X": Position("X", qty, avg)} if qty else {}
        self.portfolio = Portfolio(cash=500.0, positions=positions)

    def history(self, symbol: str, lookback: int) -> list[Bar]:
        return self._h[-lookback:]


def _calm(n: int = 30) -> list[Bar]:
    return [_bar(i, 100.0) for i in range(n)]  # ATR = 2 (range 2, no gaps)


def _step(overlay: ExitOverlay, hist: list[Bar], qty: float = 1.0, avg: float = 100.0):  # type: ignore[no-untyped-def]
    return overlay.on_bar(hist[-1].ts, {"X": hist[-1]}, _Ctx(hist, qty, avg))


def _weights(intents) -> list[float]:  # type: ignore[no-untyped-def]
    return [i.weight for i in intents if isinstance(i, TargetWeight)]


def test_registered_and_defaults_do_nothing() -> None:
    assert isinstance(get_strategy("filter_with_exits"), FilterWithExits)
    overlay = ExitOverlay(_Always())
    assert _weights(_step(overlay, _calm())) == [0.9]  # inner intent passes through


def test_atr_stop_fires_when_the_close_falls_far_enough() -> None:
    overlay = ExitOverlay(_Always(), stop_atr=2.0)
    hist = _calm()
    assert _weights(_step(overlay, hist)) == [0.9]  # first sighting: no exit, inner passes
    # entry 100, entry ATR 2 -> stop at 96. A close of 97 holds, 95.5 exits.
    assert _weights(_step(overlay, [*hist, _bar(30, 97.0)])) == [0.9]
    out = _weights(_step(overlay, [*hist, _bar(30, 97.0), _bar(31, 95.5)]))
    assert out == [0.0]  # the exit replaces the inner's buy this bar


def test_target_and_time_exits() -> None:
    hist = _calm()
    target = ExitOverlay(_Always(), target_atr=3.0)
    _step(target, hist)
    assert _weights(_step(target, [*hist, _bar(30, 107.0)])) == [0.0]  # 106 reached
    timed = ExitOverlay(_Always(), max_bars=3)
    seen = [
        _weights(_step(timed, [*hist, *[_bar(30 + j, 100.0) for j in range(k)]])) for k in range(3)
    ]
    assert seen == [[0.9], [0.9], [0.0]]  # the third bar in the trade exits


def test_trailing_stop_follows_the_high_close() -> None:
    overlay = ExitOverlay(_Always(), trail_atr=2.0)
    hist = _calm()
    _step(overlay, hist)
    hist2 = [*hist, _bar(30, 110.0)]
    assert _weights(_step(overlay, hist2)) == [0.9]  # new high, nothing to do
    # high close 110, ATR ~2 -> trail at ~104.7; 103 exits even though entry was 100.
    assert _weights(_step(overlay, [*hist2, _bar(31, 103.0)])) == [0.0]


def test_after_an_exit_the_symbol_stays_flat_until_the_inner_says_flat() -> None:
    class _Toggle:
        def __init__(self) -> None:
            self.want = 0.9

        def on_bar(self, ts, bars, context):  # type: ignore[no-untyped-def]
            return [TargetWeight(s, self.want) for s in bars]

    inner = _Toggle()
    overlay = ExitOverlay(inner, stop_atr=1.0)
    hist = _calm()
    _step(overlay, hist)
    assert _weights(_step(overlay, [*hist, _bar(30, 90.0)])) == [0.0]  # stopped out
    # Flat now; the inner still reads long: the overlay swallows the re-buy.
    assert _weights(_step(overlay, [*hist, _bar(31, 90.0)], qty=0.0)) == []
    inner.want = 0.0  # the signal resets...
    assert _weights(_step(overlay, [*hist, _bar(32, 90.0)], qty=0.0)) == [0.0]
    inner.want = 0.9  # ...and a fresh entry is allowed again
    assert _weights(_step(overlay, [*hist, _bar(33, 90.0)], qty=0.0)) == [0.9]


def test_negative_settings_rejected() -> None:
    with pytest.raises(ValueError):
        ExitOverlay(_Always(), stop_atr=-1.0)


def test_end_to_end_a_stop_sells_on_the_next_bars_open_and_does_not_rebuy() -> None:
    closes = [100.0] * 40 + [100.0, 100.0, 80.0, 80.0, 80.0, 80.0]
    bars = [_bar(i, c, 0.5) for i, c in enumerate(closes)]
    strategy = ExitOverlay(_Always(0.9), stop_atr=2.0)
    result = Engine(FakeAdapter(bars), SimulatedBroker(Portfolio(cash=1_000.0))).run(
        strategy, ["X"], bars[0].ts, bars[-1].ts
    )
    buys = [(ts, f) for ts, f in result.fills if f.side.name == "BUY"]
    sells = [(ts, f) for ts, f in result.fills if f.side.name == "SELL"]
    assert len(buys) == 1  # the stateless signal is not allowed to re-buy after the stop
    assert len(sells) == 1
    # The 80 close is bar 42; the exit order fills at bar 43's open, not on bar 42.
    assert sells[0][0] == bars[43].ts
