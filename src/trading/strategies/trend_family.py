"""Long-or-cash trend strategies for crypto pass 3 (ALG-119, F1-F4).

Pre-registered in ``docs/crypto-research-pass-3-scope-2026-12-26.md``. Each is one mechanism
with a small fixed grid and follows ``sma_crossover``'s conventions so results are comparable
with pass 1 and 2: it emits a target weight only when its long/cash state flips, splits
``weight`` evenly across the symbols quoted that bar, and stays flat until it has enough history.

EMA and Wilder values depend slightly on where the history window starts (their seed), so each
class asks ``context.history`` for the same fixed length every bar.
"""

from __future__ import annotations

from datetime import datetime

from trading.interfaces import StrategyContext
from trading.strategies.indicators import adx, donchian, ema, macd, sma
from trading.types import Bar, Order, TargetWeight

# History requested per bar, as a multiple of the longest window, so seeded averages settle.
SETTLE = 4


class _LongOrCash:
    """Shared plumbing: per-symbol state flips become target weights."""

    history_bars: int

    def __init__(self, weight: float) -> None:
        if not 0.0 < weight <= 1.0:
            raise ValueError(f"weight must be in (0, 1], got {weight}")
        self.weight = weight
        self._long: dict[str, bool] = {}

    @property
    def min_history_bars(self) -> int:
        return self.history_bars

    def _want_long(self, history: list[Bar], currently_long: bool) -> bool | None:
        """True/False once decidable, ``None`` while history is too short."""
        raise NotImplementedError

    def on_bar(
        self, ts: datetime, bars: dict[str, Bar], context: StrategyContext
    ) -> list[Order | TargetWeight]:
        slot = self.weight / len(bars)
        intents: list[Order | TargetWeight] = []
        for symbol in sorted(bars):
            history = context.history(symbol, self.history_bars * SETTLE)
            was_long = self._long.get(symbol, False)
            want = self._want_long(history, was_long)
            if want is None or want == was_long:
                continue
            self._long[symbol] = want
            intents.append(TargetWeight(symbol, slot if want else 0.0))
        return intents


class EmaCross(_LongOrCash):
    """F1: long while the fast EMA is at or above the slow EMA."""

    def __init__(self, fast: int = 20, slow: int = 100, weight: float = 0.95) -> None:
        if fast >= slow:
            raise ValueError(f"fast window ({fast}) must be shorter than slow ({slow})")
        super().__init__(weight)
        self.fast, self.slow = fast, slow
        self.history_bars = slow

    def _want_long(self, history: list[Bar], currently_long: bool) -> bool | None:
        f, s = ema(history, self.fast), ema(history, self.slow)
        return None if f is None or s is None or len(history) < self.slow else f >= s


class MacdCross(_LongOrCash):
    """F2: long while the MACD line is above its signal line."""

    def __init__(
        self, fast: int = 12, slow: int = 26, signal: int = 9, weight: float = 0.95
    ) -> None:
        if fast >= slow:
            raise ValueError(f"fast window ({fast}) must be shorter than slow ({slow})")
        super().__init__(weight)
        self.fast, self.slow, self.signal = fast, slow, signal
        self.history_bars = slow + signal

    def _want_long(self, history: list[Bar], currently_long: bool) -> bool | None:
        out = macd(history, self.fast, self.slow, self.signal)
        return None if out is None else out[0] > out[1]


class DonchianBreakout(_LongOrCash):
    """F3: enter above the prior ``n``-bar high, exit below the prior ``n//2``-bar low."""

    def __init__(self, n: int = 50, weight: float = 0.95) -> None:
        if n < 2:
            raise ValueError(f"n must be at least 2, got {n}")
        super().__init__(weight)
        self.n = n
        self.history_bars = n + 1

    def _want_long(self, history: list[Bar], currently_long: bool) -> bool | None:
        entry, exit_ = donchian(history, self.n), donchian(history, self.n // 2)
        if entry is None or exit_ is None:
            return None
        close = history[-1].close
        if currently_long:
            return close >= exit_[0]  # stay until the close breaks the shorter channel's low
        return close > entry[1]


class AdxTrend(_LongOrCash):
    """F4: long while the close is above its SMA and ADX shows a trend (above ``threshold``)."""

    def __init__(
        self,
        window: int = 50,
        adx_period: int = 14,
        threshold: float = 20.0,
        weight: float = 0.95,
    ) -> None:
        if window < 2 or adx_period < 1:
            raise ValueError("window must be at least 2 and adx_period at least 1")
        super().__init__(weight)
        self.window, self.adx_period, self.threshold = window, adx_period, threshold
        self.history_bars = max(window, 2 * adx_period)

    def _want_long(self, history: list[Bar], currently_long: bool) -> bool | None:
        avg, strength = sma(history, self.window), adx(history, self.adx_period)
        if avg is None or strength is None:
            return None
        return history[-1].close > avg and strength > self.threshold
