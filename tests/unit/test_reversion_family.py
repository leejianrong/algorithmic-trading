"""bollinger_reversion and stochastic_reversion with the optional weekly gate (ALG-120)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from trading.strategies import get_strategy
from trading.strategies.reversion_family import BollingerReversion, StochasticReversion
from trading.types import Bar, Portfolio, TargetWeight

MONDAY = datetime(2024, 1, 1, tzinfo=UTC)


class _Ctx:
    def __init__(self, hist: list[Bar]) -> None:
        self._h = hist
        self.portfolio = Portfolio(cash=1_000.0)

    def history(self, symbol: str, lookback: int) -> list[Bar]:
        return self._h[-lookback:]


def _play(strategy, closes: list[float]) -> list[float | None]:  # type: ignore[no-untyped-def]
    """Per bar: the emitted weight for X, or None when nothing was emitted."""
    bars = [
        Bar("X", MONDAY + timedelta(days=i), c, c + 0.5, c - 0.5, c, 1_000)
        for i, c in enumerate(closes)
    ]
    out: list[float | None] = []
    for i in range(len(bars)):
        got = strategy.on_bar(bars[i].ts, {"X": bars[i]}, _Ctx(bars[: i + 1]))
        w = [t.weight for t in got if isinstance(t, TargetWeight)]
        out.append(w[0] if w else None)
    return out


FLAT_THEN_DIP = [*([100.0] * 25), 80.0, 85.0, 100.0, 100.0]


def test_registered() -> None:
    assert isinstance(get_strategy("bollinger_reversion"), BollingerReversion)
    assert isinstance(get_strategy("stochastic_reversion"), StochasticReversion)


def test_bollinger_buys_the_dip_and_sells_at_the_mid_line() -> None:
    steps = _play(BollingerReversion(20, 2.0), FLAT_THEN_DIP)
    assert steps[25] == pytest.approx(0.95)  # 80 is far below the lower band
    assert steps[27] == 0.0  # back at 100, above the (dip-depressed) mid-line
    assert steps[26] is None  # 85 is still below the mid-line: stays long, no new intent
    assert steps[:25] == [None] * 25


def test_stochastic_buys_oversold_and_sells_overbought() -> None:
    closes = [*([100.0] * 15), 90.0, 85.0, 100.0, 110.0, 120.0]
    steps = _play(StochasticReversion(), closes)
    assert any(w and w > 0 for w in steps)
    assert [w for w in steps if w is not None][-1] == 0.0


def test_the_gate_blocks_dip_buying_in_a_falling_market() -> None:
    falling = [200.0 - i for i in range(90)]
    falling[-1] -= 40.0  # a sharp dip below the lower band inside a weekly down-trend
    assert _play(BollingerReversion(20, 2.0, gate=False), falling)[-1] is not None
    assert _play(BollingerReversion(20, 2.0, gate=True), falling)[-1] is None


def test_the_gate_allows_dip_buying_in_a_rising_market() -> None:
    rising = [100.0 + i for i in range(90)]
    rising[-1] -= 25.0
    assert _play(BollingerReversion(20, 2.0, gate=True), rising)[-1] == pytest.approx(0.95)


def test_bad_arguments() -> None:
    with pytest.raises(ValueError):
        BollingerReversion(n=1)
    with pytest.raises(ValueError):
        StochasticReversion(low=80, high=20)
