"""Small indicator helpers for strategies. No look-ahead: these only ever see the
bars a strategy is handed, which end at the current bar (ADR-0001).
"""

from __future__ import annotations

import math
from itertools import pairwise

from trading.types import Bar


def sma(bars: list[Bar], n: int) -> float | None:
    """Simple moving average of the last ``n`` closes, or ``None`` if too few bars."""
    if n <= 0:
        raise ValueError(f"sma window must be positive, got {n}")
    if len(bars) < n:
        return None
    window = bars[-n:]
    return sum(bar.close for bar in window) / n


def rolling_std(bars: list[Bar], n: int) -> float | None:
    """Population standard deviation of the last ``n`` closes, or ``None`` if too few.

    Population (divide by ``n``, not ``n - 1``) so the value is a plain RMS spread
    around the same window's mean that :func:`sma` reports.
    """
    if n <= 0:
        raise ValueError(f"rolling_std window must be positive, got {n}")
    if len(bars) < n:
        return None
    window = bars[-n:]
    mean = sum(bar.close for bar in window) / n
    variance = sum((bar.close - mean) ** 2 for bar in window) / n
    return math.sqrt(variance)


def bollinger(bars: list[Bar], n: int, num_std: float = 2.0) -> tuple[float, float, float] | None:
    """Bollinger bands as ``(lower, mid, upper)``, or ``None`` if too few bars.

    ``mid`` is the ``n``-period :func:`sma`; the bands sit ``num_std`` population
    standard deviations either side of it.
    """
    if num_std < 0:
        raise ValueError(f"num_std must be non-negative, got {num_std}")
    mid = sma(bars, n)
    sd = rolling_std(bars, n)
    if mid is None or sd is None:
        return None
    return (mid - num_std * sd, mid, mid + num_std * sd)


def rsi(bars: list[Bar], period: int) -> float | None:
    """RSI over the last ``period`` close-to-close changes.

    Uses a simple average of gains and losses (Cutler's variant) so the value is
    a pure function of the window and easy to reason about. Needs ``period + 1``
    closes (``period`` changes); returns ``None`` when there are too few bars.
    Ranges in ``[0, 100]``: ``100`` when every change is a gain, ``0`` when every
    change is a loss, and ``50`` for a perfectly flat window.
    """
    if period <= 0:
        raise ValueError(f"rsi period must be positive, got {period}")
    if len(bars) < period + 1:
        return None
    window = bars[-(period + 1) :]
    gains = 0.0
    losses = 0.0
    for prev, cur in pairwise(window):
        delta = cur.close - prev.close
        if delta >= 0:
            gains += delta
        else:
            losses -= delta
    avg_gain = gains / period
    avg_loss = losses / period
    if avg_loss == 0:
        return 100.0 if avg_gain > 0 else 50.0
    rs = avg_gain / avg_loss
    return 100.0 - 100.0 / (1.0 + rs)


def _ema_series(values: list[float], n: int) -> list[float]:
    """EMA of ``values``: seeded with the SMA of the first ``n``, then ``2/(n+1)`` smoothing.

    The result has ``len(values) - n + 1`` entries (empty when there are too few). Because
    of the seed, the last value depends slightly on where the window starts, so a strategy
    must ask ``context.history`` for the same fixed length every bar.
    """
    if n <= 0:
        raise ValueError(f"ema window must be positive, got {n}")
    if len(values) < n:
        return []
    alpha = 2.0 / (n + 1)
    out = [sum(values[:n]) / n]
    for v in values[n:]:
        out.append(out[-1] + alpha * (v - out[-1]))
    return out


def ema(bars: list[Bar], n: int) -> float | None:
    """Exponential moving average of closes, or ``None`` with fewer than ``n`` bars."""
    series = _ema_series([b.close for b in bars], n)
    return series[-1] if series else None


def macd(
    bars: list[Bar], fast: int = 12, slow: int = 26, signal: int = 9
) -> tuple[float, float, float] | None:
    """MACD as ``(macd, signal_line, histogram)``, or ``None`` if too few bars.

    ``macd`` is ``EMA(fast) - EMA(slow)`` of closes; ``signal_line`` is the ``signal``-period
    EMA of the MACD series; the histogram is their difference. Needs ``slow + signal - 1`` bars.
    """
    if fast >= slow:
        raise ValueError(f"macd fast ({fast}) must be shorter than slow ({slow})")
    closes = [b.close for b in bars]
    fast_s, slow_s = _ema_series(closes, fast), _ema_series(closes, slow)
    if not slow_s:
        return None
    macd_s = [f - sl for f, sl in zip(fast_s[slow - fast :], slow_s, strict=True)]
    sig_s = _ema_series(macd_s, signal)
    if not sig_s:
        return None
    return (macd_s[-1], sig_s[-1], macd_s[-1] - sig_s[-1])


def _true_ranges(bars: list[Bar]) -> list[float]:
    return [
        max(cur.high - cur.low, abs(cur.high - prev.close), abs(cur.low - prev.close))
        for prev, cur in pairwise(bars)
    ]


def _wilder(values: list[float], n: int) -> list[float]:
    """Wilder smoothing: seeded with the mean of the first ``n``, then ``(prev*(n-1)+x)/n``."""
    if len(values) < n:
        return []
    out = [sum(values[:n]) / n]
    for v in values[n:]:
        out.append((out[-1] * (n - 1) + v) / n)
    return out


def atr(bars: list[Bar], n: int) -> float | None:
    """Average true range (Wilder), or ``None`` with fewer than ``n + 1`` bars."""
    if n <= 0:
        raise ValueError(f"atr period must be positive, got {n}")
    series = _wilder(_true_ranges(bars), n)
    return series[-1] if series else None


def adx(bars: list[Bar], n: int = 14) -> float | None:
    """Average directional index (Wilder), 0-100: trend *strength*, not direction.

    Needs ``2n`` bars (``n`` smoothed DX values, each needing ``n`` directional moves).
    """
    if n <= 0:
        raise ValueError(f"adx period must be positive, got {n}")
    if len(bars) < 2 * n:
        return None
    plus_dm, minus_dm = [], []
    for prev, cur in pairwise(bars):
        up, down = cur.high - prev.high, prev.low - cur.low
        plus_dm.append(up if up > down and up > 0 else 0.0)
        minus_dm.append(down if down > up and down > 0 else 0.0)
    tr_s = _wilder(_true_ranges(bars), n)
    plus_s, minus_s = _wilder(plus_dm, n), _wilder(minus_dm, n)
    dx: list[float] = []
    for tr, p, m in zip(tr_s, plus_s, minus_s, strict=True):
        if tr == 0:
            dx.append(0.0)
            continue
        pdi, mdi = 100.0 * p / tr, 100.0 * m / tr
        dx.append(0.0 if pdi + mdi == 0 else 100.0 * abs(pdi - mdi) / (pdi + mdi))
    out = _wilder(dx, n)
    return out[-1] if out else None


def stochastic(bars: list[Bar], k: int = 14, d: int = 3) -> tuple[float, float] | None:
    """Stochastic oscillator as ``(%K, %D)`` on a 0-100 scale, or ``None`` if too few bars.

    ``%K`` places the close inside the last ``k`` bars' high-low range (50 when the range is
    zero); ``%D`` is the simple mean of the last ``d`` values of ``%K``. Needs ``k + d - 1`` bars.
    """
    if k <= 0 or d <= 0:
        raise ValueError(f"stochastic k and d must be positive, got {k}, {d}")
    if len(bars) < k + d - 1:
        return None
    ks = []
    for i in range(len(bars) - d + 1, len(bars) + 1):
        window = bars[i - k : i]
        low, high = min(b.low for b in window), max(b.high for b in window)
        ks.append(50.0 if high == low else 100.0 * (window[-1].close - low) / (high - low))
    return (ks[-1], sum(ks) / d)


def donchian(bars: list[Bar], n: int) -> tuple[float, float] | None:
    """Channel ``(lowest low, highest high)`` of the ``n`` bars **before** the latest one.

    The latest bar is excluded on purpose: a breakout is the latest close leaving the range the
    previous ``n`` bars set, so including it would make a breakout impossible. Needs ``n + 1`` bars.
    """
    if n <= 0:
        raise ValueError(f"donchian window must be positive, got {n}")
    if len(bars) < n + 1:
        return None
    prior = bars[-(n + 1) : -1]
    return (min(b.low for b in prior), max(b.high for b in prior))


def regression_slope(bars: list[Bar], n: int) -> float | None:
    """Least-squares slope of the last ``n`` closes per bar, as a fraction of their mean.

    Dividing by the mean makes it comparable across coins priced in the cents and in the
    tens of thousands. ``None`` with fewer than ``n`` bars; ``n`` must be at least 2.
    """
    if n < 2:
        raise ValueError(f"regression window must be at least 2, got {n}")
    if len(bars) < n:
        return None
    ys = [b.close for b in bars[-n:]]
    x_mean, y_mean = (n - 1) / 2.0, sum(ys) / n
    num = sum((i - x_mean) * (y - y_mean) for i, y in enumerate(ys))
    den = sum((i - x_mean) ** 2 for i in range(n))
    return (num / den) / y_mean if y_mean else 0.0


def weekly_closes(bars: list[Bar]) -> list[float]:
    """Closes of the **completed** ISO weeks (Mon-Sun, UTC) found in daily ``bars``.

    A week is complete once a bar from a later week exists or its own last bar is a Sunday.
    The week still in progress is dropped, so a gate built on this never reads a close the
    market has not finished making (no look-ahead into the current week).
    """
    closes: list[float] = []
    current: tuple[int, int] | None = None
    last_close = 0.0
    for bar in bars:
        iso = bar.ts.isocalendar()
        key = (iso.year, iso.week)
        if current is not None and key != current:
            closes.append(last_close)
        current, last_close = key, bar.close
    if bars and bars[-1].ts.weekday() == 6:
        closes.append(last_close)
    return closes


def weekly_trend_up(bars: list[Bar], n: int = 10) -> bool | None:
    """True when the last completed weekly close is above the SMA of the last ``n`` of them.

    A higher-timeframe gate: a daily or faster signal can stand down against a strong weekly
    trend. ``None`` until ``n`` weeks have completed.
    """
    if n <= 0:
        raise ValueError(f"weekly window must be positive, got {n}")
    weekly = weekly_closes(bars)
    if len(weekly) < n:
        return None
    return weekly[-1] > sum(weekly[-n:]) / n
