"""Exit overlay: ATR stops, ATR target, trailing stop and time exit around any strategy (ALG-122).

ADR-0092. The bench used to leave a position only when a strategy's own signal flipped. This wraps
a strategy and, each completed bar, checks every open position against four optional exits; a hit
becomes an ordinary ``TargetWeight(symbol, 0.0)`` that fills on the **next** bar like any order
(ADR-0001). It touches no engine code, so backtest and paper take the same path (ADR-0002) and
nothing changes for strategies that do not use it.

* **stop** — close at or below ``entry - stop_atr * ATR(entry)``.
* **target** — close at or above ``entry + target_atr * ATR(entry)``.
* **trail** — close at or below ``highest close since entry - trail_atr * ATR(now)``.
* **time** — ``max_bars`` bars have passed since the position was first seen.

``0`` switches an exit off. Entry price is the portfolio's average price, and the entry ATR and
bar count are taken the first bar the overlay sees the position. After an exit the overlay holds
that symbol flat until the wrapped strategy itself next says "flat", so a stateless signal that
still reads long cannot re-buy on the very next bar (the stop would then be a no-op).

Daily bars only see the close, so a stop fills a bar after it is crossed, at that bar's open;
intrabar stop fills are not modelled.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from trading.interfaces import Strategy, StrategyContext
from trading.strategies.indicators import atr
from trading.strategies.sma_crossover import SmaCrossover
from trading.types import Bar, Order, TargetWeight

ATR_PERIOD = 14


@dataclass
class _Track:
    entry_atr: float
    bars_held: int = 0
    high_close: float = 0.0


class ExitOverlay:
    """Wrap ``inner`` with optional ATR stop/target, trailing stop and time exit."""

    def __init__(
        self,
        inner: Strategy,
        *,
        stop_atr: float = 0.0,
        target_atr: float = 0.0,
        trail_atr: float = 0.0,
        max_bars: int = 0,
    ) -> None:
        if min(stop_atr, target_atr, trail_atr) < 0 or max_bars < 0:
            raise ValueError("exit settings must be non-negative (0 switches an exit off)")
        self.inner = inner
        self.stop_atr, self.target_atr = stop_atr, target_atr
        self.trail_atr, self.max_bars = trail_atr, max_bars
        self._track: dict[str, _Track] = {}
        self._blocked: set[str] = set()

    @property
    def min_history_bars(self) -> int:
        inner = getattr(self.inner, "min_history_bars", 1)
        return max(int(inner), ATR_PERIOD + 1)

    def on_bar(
        self, ts: datetime, bars: dict[str, Bar], context: StrategyContext
    ) -> list[Order | TargetWeight]:
        intents = list(self.inner.on_bar(ts, bars, context))
        held = {s for s, p in context.portfolio.positions.items() if p.qty > 0}
        for symbol in list(self._track):
            if symbol not in held:
                del self._track[symbol]

        exits: dict[str, TargetWeight] = {}
        for symbol in sorted(held & set(bars)):
            reason = self._exit_reason(symbol, bars[symbol], context)
            if reason:
                exits[symbol] = TargetWeight(symbol, 0.0)
                self._blocked.add(symbol)
                self._track.pop(symbol, None)

        out: list[Order | TargetWeight] = []
        for intent in intents:
            if isinstance(intent, TargetWeight):
                if intent.symbol in exits:
                    continue  # the exit wins this bar
                if intent.symbol in self._blocked:
                    if intent.weight > 0:
                        continue  # still re-entering on a signal that never reset
                    self._blocked.discard(intent.symbol)
            out.append(intent)
        out.extend(exits.values())
        return out

    def _exit_reason(self, symbol: str, bar: Bar, context: StrategyContext) -> str | None:
        history = context.history(symbol, ATR_PERIOD * 4)
        now_atr = atr(history, ATR_PERIOD)
        position = context.portfolio.positions[symbol]
        track = self._track.get(symbol)
        if track is None:
            if now_atr is None:
                return None  # cannot size an exit yet; try again next bar
            track = self._track[symbol] = _Track(now_atr, 0, bar.close)
        track.bars_held += 1
        track.high_close = max(track.high_close, bar.close)
        entry, close = position.avg_price, bar.close

        if self.stop_atr and close <= entry - self.stop_atr * track.entry_atr:
            return "stop"
        if self.target_atr and close >= entry + self.target_atr * track.entry_atr:
            return "target"
        if (
            self.trail_atr
            and now_atr is not None
            and close <= track.high_close - self.trail_atr * now_atr
        ):
            return "trail"
        if self.max_bars and track.bars_held >= self.max_bars:
            return "time"
        return None


class FilterWithExits(ExitOverlay):
    """F8: the fixed price-above-SMA filter (``window`` days, default 50) with the exits above."""

    def __init__(
        self,
        window: int = 50,
        stop_atr: float = 0.0,
        target_atr: float = 0.0,
        trail_atr: float = 0.0,
        max_bars: int = 0,
        weight: float = 0.95,
    ) -> None:
        super().__init__(
            SmaCrossover(fast=1, slow=window, weight=weight),
            stop_atr=stop_atr,
            target_atr=target_atr,
            trail_atr=trail_atr,
            max_bars=max_bars,
        )
