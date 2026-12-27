"""Long-or-cash reversion strategies for crypto pass 3 (ALG-120, F5 and F6).

Pre-registered in ``docs/crypto-research-pass-3-scope-2026-12-26.md``. Both buy weakness and sell
strength, so a strong downtrend is their failure mode. ``gate=True`` adds one condition to
**entries only**: the weekly trend must be up (:func:`weekly_trend_up`), i.e. buy dips in an
up-trending market, never in a falling one. Exits ignore the gate.
"""

from __future__ import annotations

from trading.strategies.indicators import bollinger, stochastic, weekly_trend_up
from trading.strategies.trend_family import LongOrCash
from trading.types import Bar

# Daily bars needed so ten completed weeks exist whatever weekday it is.
WEEKLY_GATE_BARS = 84


class BollingerReversion(LongOrCash):
    """F5: buy a close below the lower band, sell once the close is back at the mid-line."""

    def __init__(
        self, n: int = 20, k: float = 2.0, gate: bool = False, weight: float = 0.95
    ) -> None:
        if n < 2 or k <= 0:
            raise ValueError("n must be at least 2 and k positive")
        super().__init__(weight)
        self.n, self.k, self.gate = n, k, gate
        self.history_bars = max(n, WEEKLY_GATE_BARS if gate else 0)

    def _want_long(self, history: list[Bar], currently_long: bool) -> bool | None:
        bands = bollinger(history, self.n, self.k)
        if bands is None:
            return None
        lower, mid, _ = bands
        close = history[-1].close
        if currently_long:
            return close < mid
        if close >= lower:
            return False
        return self._gate_open(history)

    def _gate_open(self, history: list[Bar]) -> bool | None:
        if not self.gate:
            return True
        return weekly_trend_up(history, 10)


class StochasticReversion(LongOrCash):
    """F6: buy when %K falls below ``low`` (20), sell when it rises above ``high`` (80)."""

    def __init__(
        self,
        k: int = 14,
        d: int = 3,
        low: float = 20.0,
        high: float = 80.0,
        gate: bool = False,
        weight: float = 0.95,
    ) -> None:
        if k < 1 or d < 1 or not 0.0 <= low < high <= 100.0:
            raise ValueError("need k, d >= 1 and 0 <= low < high <= 100")
        super().__init__(weight)
        self.k, self.d, self.low, self.high, self.gate = k, d, low, high, gate
        self.history_bars = max(k + d, WEEKLY_GATE_BARS if gate else 0)

    def _want_long(self, history: list[Bar], currently_long: bool) -> bool | None:
        out = stochastic(history, self.k, self.d)
        if out is None:
            return None
        pct_k = out[0]
        if currently_long:
            return pct_k <= self.high
        if pct_k >= self.low:
            return False
        return True if not self.gate else weekly_trend_up(history, 10)
