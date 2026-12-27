"""Candlestick reversal signals for crypto pass 3 (ALG-123, F7, exploratory).

Pre-registered with the smallest budget (3 trials, one strategy per pattern, **no free parameters**)
and low expectations: these fire often and no solid out-of-sample evidence for them on liquid
assets is known. Exact definitions, with every number used:

* **doji** — ``|close - open| <= 0.1 * (high - low)`` and a non-zero range.
* **bullish engulfing** — the previous bar closed down, this bar closed up, opened at or below the
  previous close and closed at or above the previous open.
* **hammer** — non-zero range, lower shadow at least twice the body, upper shadow at most 10% of
  the range.

Each strategy buys the close of a pattern bar that follows a decline (the previous bar's close is
below the close three bars before it) and holds a fixed 5 bars, then returns to cash. Long-or-cash,
like the rest of the family.
"""

from __future__ import annotations

from trading.strategies.trend_family import LongOrCash
from trading.types import Bar

DECLINE_BARS = 3
HOLD_BARS = 5


def is_doji(bar: Bar) -> bool:
    rng = bar.high - bar.low
    return rng > 0 and abs(bar.close - bar.open) <= 0.1 * rng


def is_bullish_engulfing(prev: Bar, bar: Bar) -> bool:
    return (
        prev.close < prev.open
        and bar.close > bar.open
        and bar.open <= prev.close
        and bar.close >= prev.open
    )


def is_hammer(bar: Bar) -> bool:
    rng = bar.high - bar.low
    if rng <= 0:
        return False
    body = abs(bar.close - bar.open)
    lower = min(bar.open, bar.close) - bar.low
    upper = bar.high - max(bar.open, bar.close)
    return lower >= 2 * body and upper <= 0.1 * rng


class _CandleReversal(LongOrCash):
    history_bars = DECLINE_BARS + 2

    def __init__(self, weight: float = 0.95) -> None:
        super().__init__(weight)
        self._age: dict[str, int] = {}

    def _pattern(self, history: list[Bar]) -> bool:
        raise NotImplementedError

    def _want_long(self, history: list[Bar], currently_long: bool) -> bool | None:
        if len(history) < self.history_bars:
            return None
        symbol = history[-1].symbol
        if currently_long:
            self._age[symbol] = self._age.get(symbol, 0) + 1
            return self._age[symbol] < HOLD_BARS
        self._age[symbol] = 0
        after_decline = history[-2].close < history[-2 - DECLINE_BARS].close
        return after_decline and self._pattern(history)


class DojiReversal(_CandleReversal):
    def _pattern(self, history: list[Bar]) -> bool:
        return is_doji(history[-1])


class EngulfingReversal(_CandleReversal):
    def _pattern(self, history: list[Bar]) -> bool:
        return is_bullish_engulfing(history[-2], history[-1])


class HammerReversal(_CandleReversal):
    def _pattern(self, history: list[Bar]) -> bool:
        return is_hammer(history[-1])
