"""Is the session healthy? Read-only facts for the dashboard's lamps (ALG-106).

Everything here is derived from files the launcher and the session already write
(``launch.env``, ``paper_state.json``, the log, ``fill_divergence.csv``) plus
``/proc/<pid>`` for liveness; nothing talks to the session. Each lamp gets a
``level``: ``ok`` / ``watch`` / ``bad`` / ``unknown``. ``unknown`` is distinct
from ``ok``: a frozen run must not look healthy because its last numbers were fine.

Limits, stated rather than hidden: liveness needs the dashboard on the session's
host (``/proc``); the US-equity "asleep" test ignores exchange holidays, so a
holiday reads as ``late`` rather than ``asleep`` (a watch, never silence); the
restart count is runs started today beyond the first, so a deliberate stop and
start counts.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

_INTERVAL_RE = re.compile(r"^(\d+)([smhd])$")
_UNIT_SECONDS = {"s": 1, "m": 60, "h": 3600, "d": 86400}

# A bar is acted on once complete (ts + interval); the next lands one interval later.
# This grace covers the provider's lag before the bar appears.
BAR_GRACE_SECONDS = 90
DRAWDOWN_WATCH_FRACTION = 0.75
COST_WATCH_RATIO = 2.0
COST_BAD_RATIO = 4.0
_NY = ZoneInfo("America/New_York")


def interval_seconds(interval: str | None) -> float | None:
    """``"5m"`` -> 300.0; ``None`` when absent or not of that form."""
    m = _INTERVAL_RE.match(interval or "")
    return int(m.group(1)) * _UNIT_SECONDS[m.group(2)] if m else None


def _parse_ts(value: Any) -> datetime | None:
    try:
        ts = datetime.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None
    return ts if ts.tzinfo else ts.replace(tzinfo=UTC)


def process_alive(pid: int | None, proc_root: Path = Path("/proc")) -> bool | None:
    """True/False from ``/proc/<pid>``, ``None`` when it cannot tell (no pid, no procfs)."""
    if pid is None or not proc_root.is_dir():
        return None
    try:
        cmdline = (proc_root / str(pid) / "cmdline").read_bytes()
    except OSError:
        return False
    # Guard against pid reuse: the process must still be a trading session.
    return b"trading" in cmdline


def us_equity_open(now: datetime) -> bool:
    """Regular session 09:30-16:00 ET on a weekday (holidays are not modelled)."""
    local = now.astimezone(_NY)
    if local.weekday() >= 5:
        return False
    minutes = local.hour * 60 + local.minute
    return 9 * 60 + 30 <= minutes < 16 * 60


def _bars(state: dict[str, Any] | None, meta: dict[str, Any], now: datetime) -> dict[str, Any]:
    secs = interval_seconds(meta.get("interval"))
    last = _parse_ts(state.get("ts")) if state else None
    if last is None or secs is None:
        return {"level": "unknown", "state": "waiting", "last_ts": None, "next_in_s": None}
    expected = last + timedelta(seconds=2 * secs)  # next bar completes then
    next_in = (expected - now).total_seconds()
    base = {"last_ts": last.isoformat(), "next_in_s": round(next_in), "interval_s": secs}
    if meta.get("market") == "us_equity" and not us_equity_open(now):
        return {**base, "level": "ok", "state": "asleep"}
    overdue = -next_in - BAR_GRACE_SECONDS
    if overdue <= 0:
        return {**base, "level": "ok", "state": "flowing"}
    if overdue <= secs:
        return {**base, "level": "watch", "state": "late"}
    return {**base, "level": "bad", "state": "stale"}


def _starts_today(out_dir: Path, meta: dict[str, Any], now: datetime) -> int:
    """Runs of the same market in the out root that started on today's UTC date."""
    from trading.dashboard.live_payload import read_launch_meta

    today = now.astimezone(UTC).date().isoformat()
    count = 0
    try:
        siblings = [p for p in out_dir.parent.iterdir() if p.is_dir()]
    except OSError:
        return 0
    for sibling in siblings:
        other = read_launch_meta(sibling)
        if other["market"] == meta.get("market") and str(other["started_utc"] or "").startswith(
            today
        ):
            count += 1
    return count


def build_health(
    out_dir: Path,
    *,
    meta: dict[str, Any],
    state: dict[str, Any] | None,
    series: list[dict[str, Any]],
    rejections: int,
    fills: list[dict[str, Any]],
    divergence: dict[str, Any] | None,
    max_drawdown: float,
    now: datetime | None = None,
    proc_root: Path = Path("/proc"),
) -> dict[str, Any]:
    """The six lamps' facts and levels for one session (see the module docstring)."""
    now = now or datetime.now(UTC)
    alive = process_alive(meta.get("pid"), proc_root)
    process = {
        "level": "unknown" if alive is None else ("ok" if alive else "bad"),
        "state": "unknown" if alive is None else ("alive" if alive else "down"),
        "pid": meta.get("pid"),
        "started_utc": meta.get("started_utc"),
    }
    bars = _bars(state, meta, now)
    frozen = process["level"] == "bad" or bars["level"] == "bad"

    peak = max((p["equity"] for p in series), default=None)
    equity = state.get("equity") if state else None
    drawdown = max(0.0, (peak - equity) / peak) if peak and equity is not None else None
    if state is None or frozen:
        halt_level = "unknown"
    elif state.get("halted"):
        halt_level = "bad"
    elif drawdown is not None and drawdown >= DRAWDOWN_WATCH_FRACTION * max_drawdown:
        halt_level = "watch"
    else:
        halt_level = "ok"
    halt = {
        "level": halt_level,
        "state": "latched" if state and state.get("halted") else "clear",
        "drawdown": drawdown,
        "limit": max_drawdown,
    }

    venue = sum(1 for f in fills if f.get("outcome") not in (None, "", "filled"))
    rej_level = "unknown" if frozen else ("watch" if rejections or venue else "ok")
    rejected = {"level": rej_level, "guardrail": rejections, "venue": venue}

    starts = _starts_today(out_dir, meta, now) if meta.get("started_utc") else 0
    restarts_n = max(0, starts - 1)
    restarts = {
        "level": "bad" if restarts_n >= 3 else "watch" if restarts_n else "ok",
        "today": restarts_n,
        "supervised": bool(meta.get("supervised")),
    }

    mean = divergence.get("mean_realized_slippage_bps") if divergence else None
    model = divergence.get("mean_modelled_slippage_bps") if divergence else None
    sufficient = bool(divergence and divergence.get("sufficient_sample"))
    ratio = mean / model if mean is not None and model else None
    if frozen or ratio is None or not sufficient:
        cost_level = "unknown"
    elif ratio >= COST_BAD_RATIO:
        cost_level = "bad"
    elif ratio >= COST_WATCH_RATIO:
        cost_level = "watch"
    else:
        cost_level = "ok"
    cost = {"level": cost_level, "mean_bps": mean, "model_bps": model, "ratio": ratio}

    return {
        "now": now.isoformat(),
        "process": process,
        "bars": bars,
        "halt": halt,
        "rejections": rejected,
        "restarts": restarts,
        "cost": cost,
    }
