"""Hand-computed checks for the RSI and Bollinger indicator helpers.

Each expectation is worked out by hand on a small crafted close series so the
formulas are pinned, including the ``None``-when-too-few-bars guard.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

import pytest

from trading.strategies import indicators as ind
from trading.strategies.indicators import bollinger, rolling_std, rsi
from trading.types import Bar


def _bars(closes: Sequence[float]) -> list[Bar]:
    ts = datetime(2024, 1, 1, tzinfo=UTC)
    return [Bar("AAA", ts, c, c, c, c, 100) for c in closes]


def test_rsi_all_gains_is_100() -> None:
    # Every close-to-close change is a gain -> avg_loss 0 -> RSI 100.
    assert rsi(_bars([1, 2, 3, 4, 5]), period=4) == pytest.approx(100.0)


def test_rsi_all_losses_is_0() -> None:
    assert rsi(_bars([5, 4, 3, 2, 1]), period=4) == pytest.approx(0.0)


def test_rsi_flat_window_is_50() -> None:
    # No gains and no losses -> neutral 50 rather than a divide-by-zero.
    assert rsi(_bars([7, 7, 7, 7, 7]), period=4) == pytest.approx(50.0)


def test_rsi_mixed_window_matches_hand_computation() -> None:
    # closes 100,110,105,115,110; deltas +10,-5,+10,-5 over period 4.
    # avg_gain = 20/4 = 5, avg_loss = 10/4 = 2.5, RS = 2 -> RSI = 100 - 100/3.
    value = rsi(_bars([100, 110, 105, 115, 110]), period=4)
    assert value == pytest.approx(100.0 - 100.0 / 3.0)


def test_rsi_uses_only_the_last_period_plus_one_bars() -> None:
    # Leading bars beyond the window must not change the result.
    tail = [100, 110, 105, 115, 110]
    assert rsi(_bars([1, 2, 3, *tail]), period=4) == pytest.approx(rsi(_bars(tail), period=4))


def test_rsi_none_when_too_few_bars() -> None:
    # period 4 needs 5 closes; 4 is one short.
    assert rsi(_bars([1, 2, 3, 4]), period=4) is None


def test_rsi_rejects_non_positive_period() -> None:
    with pytest.raises(ValueError, match="period must be positive"):
        rsi(_bars([1, 2, 3]), period=0)


def test_rolling_std_is_population_standard_deviation() -> None:
    # Classic fixture: mean 5, variance 4, population std 2.
    assert rolling_std(_bars([2, 4, 4, 4, 5, 5, 7, 9]), 8) == pytest.approx(2.0)


def test_rolling_std_none_when_too_few_bars() -> None:
    assert rolling_std(_bars([1, 2]), 3) is None


def test_bollinger_bands_sit_num_std_around_the_sma() -> None:
    band = bollinger(_bars([2, 4, 4, 4, 5, 5, 7, 9]), 8, num_std=2.0)
    assert band is not None
    lower, mid, upper = band
    # sma 5, std 2, 2 std -> (1, 5, 9).
    assert (lower, mid, upper) == pytest.approx((1.0, 5.0, 9.0))


def test_bollinger_none_when_too_few_bars() -> None:
    assert bollinger(_bars([1, 2]), 3) is None


# --- ALG-118: EMA, MACD, ATR, ADX, stochastic, Donchian, regression slope ---------------


def _hlc(rows: Sequence[tuple[float, float, float]]) -> list[Bar]:
    base = datetime(2024, 1, 1, tzinfo=UTC)
    return [
        Bar("X", base + timedelta(days=i), c, h, lo, c, 1_000) for i, (h, lo, c) in enumerate(rows)
    ]


def _closes(values: list[float]) -> list[Bar]:
    return _hlc([(v, v, v) for v in values])


def test_ema_is_seeded_with_the_sma_then_smoothed() -> None:
    assert ind.ema(_closes([1, 2, 3, 4, 5]), 3) == pytest.approx(4.0)  # 2 -> 3 -> 4
    assert ind.ema(_closes([1, 2]), 3) is None


def test_macd_on_a_straight_line_is_a_constant_gap_with_zero_histogram() -> None:
    out = ind.macd(_closes([1, 2, 3, 4, 5, 6]), fast=2, slow=3, signal=2)
    assert out == pytest.approx((0.5, 0.5, 0.0))
    assert ind.macd(_closes([1, 2, 3]), fast=2, slow=3, signal=2) is None
    with pytest.raises(ValueError):
        ind.macd(_closes([1] * 40), fast=26, slow=12)


def test_atr_uses_the_true_range_with_wilder_smoothing() -> None:
    bars = _hlc([(10, 8, 9), (11, 9, 10), (12, 9, 11)])
    assert ind.atr(bars, 2) == pytest.approx(2.5)  # TRs 2 and 3
    bars = _hlc([(10, 8, 9), (11, 9, 10), (12, 9, 11), (11, 10, 10)])
    assert ind.atr(bars, 2) == pytest.approx(1.75)  # (2.5 * 1 + TR 1) / 2
    assert ind.atr(bars[:2], 2) is None


def test_adx_reads_high_in_a_trend_and_low_in_a_range() -> None:
    trend = _hlc([(10 + i + 1, 10 + i - 1, 10 + i) for i in range(40)])
    chop = _hlc([(101, 99, 100 + (1 if i % 2 else -1) * 0.5) for i in range(40)])
    up, flat = ind.adx(trend, 14), ind.adx(chop, 14)
    assert up is not None and flat is not None
    assert 0 <= flat < 20 < 40 < up <= 100
    assert ind.adx(trend[:27], 14) is None


def test_stochastic_places_the_close_in_the_range() -> None:
    assert ind.stochastic(_closes([1, 3, 2, 3]), k=3, d=2) == pytest.approx((100.0, 75.0))
    assert ind.stochastic(_closes([5, 5, 5, 5]), k=3, d=2) == pytest.approx((50.0, 50.0))
    assert ind.stochastic(_closes([1, 2]), k=3, d=2) is None


def test_donchian_excludes_the_latest_bar() -> None:
    bars = _hlc([(8, 5, 6), (9, 4, 6), (7, 6, 6), (50, 1, 40)])
    assert ind.donchian(bars, 3) == (4, 9)  # the wild last bar is not in its own channel
    assert ind.donchian(bars[:3], 3) is None


def test_regression_slope_is_per_bar_and_relative_to_the_mean() -> None:
    assert ind.regression_slope(_closes([100, 101, 102, 103]), 4) == pytest.approx(1 / 101.5)
    assert ind.regression_slope(_closes([5, 5, 5]), 3) == pytest.approx(0.0)
    with pytest.raises(ValueError):
        ind.regression_slope(_closes([1, 2]), 1)


@pytest.mark.parametrize(
    ("fn", "is_lagged"),
    [
        (lambda b: ind.ema(b, 10), False),
        (lambda b: ind.macd(b, 5, 10, 3), False),
        (lambda b: ind.atr(b, 10), False),
        (lambda b: ind.adx(b, 7), False),
        (lambda b: ind.stochastic(b, 10, 3), False),
        (lambda b: ind.donchian(b, 10), True),  # excludes the latest bar by design
        (lambda b: ind.regression_slope(b, 10), False),
    ],
)
def test_no_look_ahead_a_value_depends_only_on_the_bars_passed(fn, is_lagged) -> None:  # type: ignore[no-untyped-def]
    rows = [(100 + i + (i % 3), 98 + i - (i % 2), 99 + i) for i in range(60)]
    past = _hlc(rows)[:40]
    different_future = _hlc([*rows[:40], *[(1, 0.5, 0.7)] * 20])[:40]
    assert fn(past) == fn(different_future)
    changed_now = _hlc([*rows[:39], (101, 60, 61)])
    if not is_lagged:
        assert fn(past) != fn(changed_now)


def _daily(start: datetime, closes: list[float]) -> list[Bar]:
    return [Bar("X", start + timedelta(days=i), c, c, c, c, 1_000) for i, c in enumerate(closes)]


MONDAY = datetime(2024, 1, 1, tzinfo=UTC)  # 2024-01-01 is a Monday


def test_weekly_closes_drops_the_week_in_progress() -> None:
    # Mon..Sun week 1 closes at 7; Mon..Wed week 2 is still open.
    bars = _daily(MONDAY, [1, 2, 3, 4, 5, 6, 7, 8, 9, 10])
    assert ind.weekly_closes(bars) == [7.0]
    # Once the Sunday bar exists the week is complete.
    bars = _daily(MONDAY, [float(i) for i in range(1, 15)])
    assert ind.weekly_closes(bars) == [7.0, 14.0]


def test_a_week_with_a_missing_sunday_completes_when_the_next_week_starts() -> None:
    bars = _daily(MONDAY, [1, 2, 3, 4, 5, 6])  # Mon..Sat
    assert ind.weekly_closes(bars) == []
    bars += _daily(MONDAY + timedelta(days=7), [9.0])
    assert ind.weekly_closes(bars) == [6.0]


def test_weekly_trend_gate_never_reads_the_unfinished_week() -> None:
    rising = [float(i) for i in range(1, 78)]  # 11 weeks complete + 0 days
    bars = _daily(MONDAY, rising[:73])  # ends on a Wednesday of week 11
    before = ind.weekly_trend_up(bars, 5)
    crashed = [*bars[:-1], Bar("X", bars[-1].ts, 0.1, 0.1, 0.1, 0.1, 1_000)]
    assert ind.weekly_trend_up(crashed, 5) == before is True
    assert ind.weekly_trend_up(bars[:20], 5) is None  # fewer than 5 completed weeks
    with pytest.raises(ValueError):
        ind.weekly_trend_up(bars, 0)
