"""ema_cross, macd_cross, donchian_breakout, adx_trend (ALG-119, pass 3 F1-F4)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from trading.strategies import get_strategy
from trading.strategies.trend_family import AdxTrend, DonchianBreakout, EmaCross, MacdCross
from trading.types import Bar, Portfolio, TargetWeight


class _Ctx:
    def __init__(self, history: dict[str, list[Bar]]) -> None:
        self._h = history
        self.portfolio = Portfolio(cash=1_000.0)

    def history(self, symbol: str, lookback: int) -> list[Bar]:
        return self._h.get(symbol, [])[-lookback:]


def _bars(symbol: str, closes: list[float], spread: float = 1.0) -> list[Bar]:
    base = datetime(2024, 1, 1, tzinfo=UTC)
    return [
        Bar(symbol, base + timedelta(days=i), c, c + spread, c - spread, c, 1_000)
        for i, c in enumerate(closes)
    ]


def _feed(strategy, series: dict[str, list[float]]) -> list[dict[str, float]]:  # type: ignore[no-untyped-def]
    """Play bars one at a time; return each bar's emitted {symbol: weight}."""
    full = {s: _bars(s, c) for s, c in series.items()}
    n = len(next(iter(full.values())))
    out = []
    for i in range(n):
        hist = {s: b[: i + 1] for s, b in full.items()}
        bars = {s: b[-1] for s, b in hist.items()}
        got = strategy.on_bar(bars[next(iter(bars))].ts, bars, _Ctx(hist))
        out.append({t.symbol: t.weight for t in got if isinstance(t, TargetWeight)})
    return out


# Geometric, not linear: on a straight ramp MACD equals its own signal line (histogram 0).
RISE = [100.0 * 1.02**i for i in range(120)]
FALL = [
    300.0 - 2.0 * i for i in range(120)
]  # linear: a geometric fall decelerates, and MACD re-arms
UP_THEN_DOWN = RISE + [RISE[-1] - 15.0 * i for i in range(1, 60)]


@pytest.mark.parametrize("name", ["ema_cross", "macd_cross", "donchian_breakout", "adx_trend"])
def test_registered(name: str) -> None:
    assert get_strategy(name) is not None


@pytest.mark.parametrize(
    "strategy",
    [
        lambda: EmaCross(10, 30),
        lambda: MacdCross(),
        lambda: DonchianBreakout(20),
        lambda: AdxTrend(window=30, adx_period=7, threshold=20.0),
    ],
)
def test_goes_long_in_a_rise_then_back_to_cash_in_a_decline(strategy) -> None:  # type: ignore[no-untyped-def]
    steps = _feed(strategy(), {"UP": UP_THEN_DOWN})
    weights = [w["UP"] for s in steps for w in [s] if "UP" in w]
    assert weights[0] > 0.0, "should enter during the rise"
    assert weights[-1] == 0.0, "should be flat after the sustained decline"


@pytest.mark.parametrize(
    "strategy",
    [lambda: EmaCross(10, 30), lambda: MacdCross(), lambda: DonchianBreakout(20)],
)
def test_never_enters_a_straight_decline(strategy) -> None:  # type: ignore[no-untyped-def]
    assert all(not s for s in _feed(strategy(), {"DN": FALL}))


def test_weight_is_split_across_symbols() -> None:
    steps = _feed(EmaCross(10, 30, weight=0.9), {"A": RISE, "B": RISE})
    first = next(s for s in steps if s)
    assert first == {"A": pytest.approx(0.45), "B": pytest.approx(0.45)}


def test_no_signal_before_enough_history() -> None:
    assert _feed(EmaCross(10, 30), {"A": RISE[:25]}) == [{}] * 25


def test_donchian_enters_on_the_breakout_bar_and_exits_on_the_short_channel() -> None:
    flat = [100.0] * 25
    closes = [*flat, 110.0, 110.0, 110.0, 110.0, 110.0, 80.0]
    steps = _feed(DonchianBreakout(20), {"X": closes})
    entered = [i for i, s in enumerate(steps) if s.get("X", 0) > 0]
    exited = [i for i, s in enumerate(steps) if s.get("X") == 0.0]
    assert entered == [25]  # the 110 close clears the prior 20-bar high of 101 (spread 1)
    assert exited == [30]  # 80 breaks the prior 10-bar low


def test_adx_gate_blocks_a_trend_that_is_too_weak() -> None:
    # Same rising series; an impossible threshold means never long.
    assert all(not s for s in _feed(AdxTrend(30, 7, 101.0), {"A": RISE}))


def test_bad_arguments() -> None:
    with pytest.raises(ValueError):
        EmaCross(50, 10)
    with pytest.raises(ValueError):
        MacdCross(26, 12)
    with pytest.raises(ValueError):
        DonchianBreakout(1)
    with pytest.raises(ValueError):
        EmaCross(weight=0.0)
