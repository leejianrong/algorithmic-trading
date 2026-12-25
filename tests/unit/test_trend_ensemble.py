"""trend_ensemble (ALG-116, H5): window votes, slot weights, band, no look-ahead."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from trading.strategies import get_strategy
from trading.strategies.trend_ensemble import TrendEnsemble
from trading.types import Bar, Portfolio, Position, TargetWeight


class _Ctx:
    def __init__(self, history: dict[str, list[Bar]], portfolio: Portfolio) -> None:
        self._h = history
        self.portfolio = portfolio

    def history(self, symbol: str, lookback: int) -> list[Bar]:
        return self._h.get(symbol, [])[-lookback:]


def _series(symbol: str, closes: list[float]) -> list[Bar]:
    base = datetime(2024, 1, 1, tzinfo=UTC)
    return [Bar(symbol, base + timedelta(days=i), c, c, c, c, 1_000) for i, c in enumerate(closes)]


def _run(
    strategy: TrendEnsemble, hist: dict[str, list[Bar]], portfolio: Portfolio | None = None
) -> dict[str, float]:
    bars = {s: h[-1] for s, h in hist.items()}
    ctx = _Ctx(hist, portfolio or Portfolio(cash=1_000.0))
    out = strategy.on_bar(next(iter(bars.values())).ts, bars, ctx)
    return {i.symbol: i.weight for i in out if isinstance(i, TargetWeight)}


RISING = [100.0 + i for i in range(220)]
FALLING = [400.0 - i for i in range(220)]


def test_registered() -> None:
    assert isinstance(get_strategy("trend_ensemble"), TrendEnsemble)


def test_full_vote_and_zero_vote_split_two_slots() -> None:
    w = _run(TrendEnsemble(), {"UP": _series("UP", RISING), "DN": _series("DN", FALLING)})
    assert w == {"DN": 0.0, "UP": pytest.approx(0.5)}


def test_short_history_votes_only_for_windows_it_can_fill() -> None:
    # 60 rising bars: only the 50-day window exists, and it votes yes -> 1/3 of a slot.
    w = _run(TrendEnsemble(), {"UP": _series("UP", RISING[:60])})
    assert w["UP"] == pytest.approx(1 / 3)


def test_a_pullback_drops_one_vote() -> None:
    closes = RISING[:200] + [RISING[199] - 80.0] * 20  # below the 50d SMA, above the 200d
    w = _run(TrendEnsemble(), {"X": _series("X", closes)})
    assert 0.0 < w["X"] < 1.0


def test_band_skips_small_changes_but_always_exits() -> None:
    hist = {"UP": _series("UP", RISING), "DN": _series("DN", FALLING)}
    price_up, price_dn = hist["UP"][-1].close, hist["DN"][-1].close
    qty = 0.5 * 1_000.0 / price_up
    held = Portfolio(cash=500.0, positions={"UP": Position("UP", qty, price_up)})
    # UP is already at its 0.5 target: inside the band, so no intent for it.
    w = _run(TrendEnsemble(band=0.05), hist, held)
    assert "UP" not in w
    # An exit (target 0) is never held back by the band.
    held2 = Portfolio(
        cash=400.0,
        positions={"DN": Position("DN", 0.01 * 1_000.0 / price_dn, price_dn)},
    )
    assert _run(TrendEnsemble(band=0.10), hist, held2)["DN"] == 0.0


def test_no_look_ahead_future_bars_do_not_change_todays_target() -> None:
    now = _series("X", RISING[:210])
    later = _series("X", RISING[:210] + [1.0] * 30)
    assert _run(TrendEnsemble(), {"X": now}) == _run(TrendEnsemble(), {"X": later[:210]})


def test_bad_band_rejected() -> None:
    with pytest.raises(ValueError):
        TrendEnsemble(band=1.0)
