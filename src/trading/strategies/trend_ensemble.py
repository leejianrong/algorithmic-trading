"""Trend ensemble: per-coin vote across fixed moving-average windows (ALG-116, H5).

Pre-registered in ``docs/crypto-research-pass-2-addendum-2026-12-24.md``. For each symbol
the signal is the fraction of the windows (50, 100, 200 days, fixed, never tuned) in which
the close is above that window's SMA; a window without enough history votes "not above".
Target weight is ``signal / N`` with N the symbols quoted this bar; the rest stays cash.

The one free parameter is ``band``: a holding is only changed when the new target differs
from the current weight by more than ``band / N`` (a fraction of one equal slot). The
addendum states the band as a fraction of equity, which for 17 coins (max slot ~5.9%)
would never let a 5-10% band trade at all; the slot-relative reading was fixed before any
run. A target of zero always exits in full. No look-ahead: only ``context.history``.
"""

from __future__ import annotations

from datetime import datetime

from trading.interfaces import StrategyContext
from trading.strategies.indicators import sma
from trading.types import Bar, Order, TargetWeight

WINDOWS = (50, 100, 200)


class TrendEnsemble:
    """Long-or-cash trend vote on every symbol, equal slots."""

    def __init__(self, band: float = 0.0) -> None:
        if not 0.0 <= band < 1.0:
            raise ValueError(f"band must be in [0, 1), got {band}")
        self.band = band

    @property
    def min_history_bars(self) -> int:
        return min(WINDOWS)

    def on_bar(
        self,
        ts: datetime,
        bars: dict[str, Bar],
        context: StrategyContext,
    ) -> list[Order | TargetWeight]:
        if not bars:
            return []
        slots = len(bars)
        portfolio = context.portfolio
        prices = {s: b.close for s, b in bars.items()}
        held = {s: p for s, p in portfolio.positions.items() if p.qty != 0}
        equity = portfolio.equity(prices) if all(s in prices for s in held) else None

        intents: list[Order | TargetWeight] = []
        for symbol in sorted(bars):
            history = context.history(symbol, max(WINDOWS))
            votes = 0
            for window in WINDOWS:
                avg = sma(history, window)
                if avg is not None and history[-1].close > avg:
                    votes += 1
            target = (votes / len(WINDOWS)) / slots
            if self.band > 0.0 and equity and target > 0.0:
                position = held.get(symbol)
                current = position.market_value(prices[symbol]) / equity if position else 0.0
                if abs(target - current) <= self.band / slots:
                    continue  # inside the band: leave the holding alone
            intents.append(TargetWeight(symbol, target))
        return intents
