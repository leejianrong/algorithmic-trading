"""Candlestick definitions and the three reversal strategies (ALG-123)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from trading.strategies import get_strategy
from trading.strategies.candles import (
    DojiReversal,
    EngulfingReversal,
    HammerReversal,
    is_bullish_engulfing,
    is_doji,
    is_hammer,
)
from trading.types import Bar, Portfolio, TargetWeight

BASE = datetime(2024, 1, 1, tzinfo=UTC)


def _b(i: int, o: float, h: float, lo: float, c: float) -> Bar:
    return Bar("X", BASE + timedelta(days=i), o, h, lo, c, 1_000)


def test_doji_needs_a_tiny_body_inside_a_real_range() -> None:
    assert is_doji(_b(0, 100.0, 110.0, 90.0, 100.5))
    assert not is_doji(_b(0, 100.0, 110.0, 90.0, 104.0))
    assert not is_doji(_b(0, 100.0, 100.0, 100.0, 100.0))  # zero range


def test_bullish_engulfing_needs_red_then_a_green_that_covers_it() -> None:
    red = _b(0, 105.0, 106.0, 99.0, 100.0)
    assert is_bullish_engulfing(red, _b(1, 99.0, 108.0, 98.0, 106.0))
    assert not is_bullish_engulfing(
        red, _b(1, 101.0, 108.0, 100.0, 106.0)
    )  # opens above prev close
    assert not is_bullish_engulfing(red, _b(1, 99.0, 104.0, 98.0, 103.0))  # does not cover the open


def test_hammer_has_a_long_lower_shadow_and_almost_no_upper_one() -> None:
    assert is_hammer(_b(0, 100.0, 101.0, 90.0, 100.5))
    assert not is_hammer(_b(0, 100.0, 110.0, 99.0, 100.5))  # long upper shadow
    assert not is_hammer(_b(0, 100.0, 101.0, 98.0, 100.0))  # lower shadow too short


class _Ctx:
    def __init__(self, hist: list[Bar]) -> None:
        self._h = hist
        self.portfolio = Portfolio(cash=1_000.0)

    def history(self, symbol: str, lookback: int) -> list[Bar]:
        return self._h[-lookback:]


def _play(strategy, bars: list[Bar]) -> list[float | None]:  # type: ignore[no-untyped-def]
    out: list[float | None] = []
    for i in range(len(bars)):
        got = strategy.on_bar(bars[i].ts, {"X": bars[i]}, _Ctx(bars[: i + 1]))
        w = [t.weight for t in got if isinstance(t, TargetWeight)]
        out.append(w[0] if w else None)
    return out


def _decline_then(pattern_bar: Bar, tail: int = 8) -> list[Bar]:
    down = [_b(i, 110.0 - 2 * i, 111.0 - 2 * i, 108.0 - 2 * i, 109.0 - 2 * i) for i in range(5)]
    flat = [_b(6 + i, 101.0, 102.0, 100.0, 101.0) for i in range(tail)]
    return [*down, pattern_bar, *flat]  # the pattern bar is dated day 5


def test_registered() -> None:
    for name in ("doji_reversal", "engulfing_reversal", "hammer_reversal"):
        assert get_strategy(name) is not None


def test_hammer_after_a_decline_buys_then_exits_after_five_bars() -> None:
    hammer = _b(5, 100.0, 101.0, 90.0, 100.5)  # close 100.5 is below the close three bars back
    steps = _play(HammerReversal(), _decline_then(hammer))
    assert steps[5] == pytest.approx(0.95)
    assert steps[10] == 0.0  # held 5 bars, then cash
    assert all(s is None for s in steps[6:10])


def test_the_same_pattern_without_a_prior_decline_does_nothing() -> None:
    up = [_b(i, 100.0 + i, 101.0 + i, 99.0 + i, 100.5 + i) for i in range(5)]
    hammer = _b(5, 106.0, 107.0, 96.0, 106.5)
    assert all(s is None for s in _play(HammerReversal(), [*up, hammer]))


def test_doji_and_engulfing_trade_their_own_patterns() -> None:
    doji = _b(5, 101.0, 106.0, 96.0, 101.2)
    assert any(s and s > 0 for s in _play(DojiReversal(), _decline_then(doji)))
    engulf = _b(5, 99.0, 112.0, 98.0, 111.0)
    steps = _play(EngulfingReversal(), _decline_then(engulf))
    # bar 4 is red (open 102, close 101); the engulfing bar opens <= 101 and closes >= 102
    assert steps[5] == pytest.approx(0.95)
