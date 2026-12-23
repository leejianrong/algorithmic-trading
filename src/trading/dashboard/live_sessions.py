"""Several live sessions behind one dashboard (ALG-108).

Pointed at an out root (``results/paper``), the dashboard finds every run folder
in it, keeps the newest run of each market as a **session** (one tab each: a
crypto session and an equity session can run the same day), and lists the rest
as **finished runs**. A session is chosen by ``?session=<market>``, an older run
by ``?run=<folder>``, the run list by ``?runs=1``; with none of them the view
opens on the run ``.last-launch`` points at, as it always has.

Read-only, like :mod:`trading.dashboard.live_payload`: this only lists folders
and reads the files the launcher and the session wrote.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from trading.dashboard.live_health import build_health
from trading.dashboard.live_payload import (
    build_live_payload,
    read_launch_meta,
    read_series,
    read_state,
    resolve_live_dir,
)

RUN_MARKERS = ("launch.cmd", "paper_state.json", "paper_session.log")
MARKET_NAMES = {"crypto": "Crypto", "us_equity": "US equity"}


def is_run_dir(path: Path) -> bool:
    return path.is_dir() and any((path / m).exists() for m in RUN_MARKERS)


def discover(root: Path) -> list[dict[str, Any]]:
    """Every run folder directly under ``root``, newest first."""
    try:
        children = [c for c in root.iterdir() if is_run_dir(c)]
    except OSError:
        return []
    runs = []
    for child in children:
        meta = read_launch_meta(child)
        try:
            mtime = child.stat().st_mtime
        except OSError:
            mtime = 0.0
        runs.append(
            {
                "name": child.name,
                "path": child,
                "market": meta["market"] or "unknown",
                "strategy": meta["strategy"],
                "interval": meta["interval"],
                "started": meta["started_utc"],
                "supervised": meta["supervised"],
                "sort": meta["started_utc"] or datetime.fromtimestamp(mtime).isoformat(),
            }
        )
    return sorted(runs, key=lambda r: r["sort"], reverse=True)


def latest_per_market(runs: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    latest: dict[str, dict[str, Any]] = {}
    for run in runs:  # newest first
        latest.setdefault(run["market"], run)
    return dict(sorted(latest.items()))


def session_state(health: dict[str, Any], state: dict[str, Any] | None) -> dict[str, str]:
    """The one word for a session's tab: Waiting, Stopped, Halted, Asleep or Running."""
    if state is None:
        return {"word": "Waiting", "level": "unknown"}
    if health["process"]["level"] == "bad" or health["bars"]["level"] == "bad":
        return {"word": "Stopped", "level": "bad"}
    if state.get("halted"):
        return {"word": "Halted", "level": "bad"}
    if health["bars"]["state"] == "asleep":
        return {"word": "Asleep", "level": "unknown"}
    return {"word": "Running", "level": "ok"}


def _quick_state(run: dict[str, Any]) -> dict[str, str]:
    path: Path = run["path"]
    meta = read_launch_meta(path)
    state = read_state(path)
    health = build_health(
        path,
        meta=meta,
        state=state,
        series=[],
        rejections=0,
        fills=[],
        divergence=None,
        max_drawdown=1.0,
    )
    return session_state(health, state)


# A supervised restart comes back within a minute or so; this bounds how long a gap between
# one run's last bar and the next run's start still counts as the same session.
CHAIN_MAX_GAP = timedelta(hours=2)
MAX_CHAIN_POINTS = 2000


def _parse(ts: Any) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def restart_chain(runs: list[dict[str, Any]], current: Path) -> list[dict[str, Any]]:
    """The runs that make up ``current``'s session, oldest first (``current`` last).

    Walks back through earlier runs of the same market while both are supervised and the
    earlier run's last bar is within :data:`CHAIN_MAX_GAP` of the later run's start (either
    side: a bar's stamp is its open time, so it can postdate the next start).
    Unsupervised (tmux) restarts do not chain: nothing says they were a restart.
    """
    by_name = {r["name"]: r for r in runs}
    cur = by_name.get(current.name)
    if cur is None:
        return []
    same = sorted((r for r in runs if r["market"] == cur["market"]), key=lambda r: r["sort"])
    idx = same.index(cur)
    chain = [cur]
    while idx > 0:
        later, earlier = same[idx], same[idx - 1]
        if not (later["supervised"] and earlier["supervised"]):
            break
        state = read_state(earlier["path"])
        end, start = _parse(state and state.get("ts")), _parse(later["started"])
        if end is None or start is None or abs(start - end) > CHAIN_MAX_GAP:
            break
        chain.insert(0, earlier)
        idx -= 1
    return chain


def chained_series(
    chain: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """One equity series across a chain, and a mark where each later run began."""
    series: list[dict[str, Any]] = []
    marks: list[dict[str, Any]] = []
    for n, run in enumerate(chain):
        if n:
            marks.append({"index": len(series), "ts": run["started"]})
        series.extend(read_series(run["path"]))
    cut = max(0, len(series) - MAX_CHAIN_POINTS)
    return series[cut:], [{**m, "index": m["index"] - cut} for m in marks if m["index"] >= cut]


def finished_runs(runs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Runs that are not the newest of their market, with their last equity."""
    keep = {r["name"] for r in latest_per_market(runs).values()}
    out = []
    for run in runs:
        if run["name"] in keep:
            continue
        state = read_state(run["path"])
        out.append(
            {
                "name": run["name"],
                "market": run["market"],
                "strategy": run["strategy"],
                "interval": run["interval"],
                "started": run["started"],
                "equity": state.get("equity") if state else None,
            }
        )
    return out


def build_dashboard_payload(
    root: str | Path,
    *,
    session: str | None = None,
    run: str | None = None,
    runs_view: bool = False,
    now: datetime | None = None,
) -> dict[str, Any]:
    """The payload for one request: the selected run, plus the tabs to switch."""
    root = Path(root)
    runs = discover(root)
    sessions = latest_per_market(runs)
    default_dir = resolve_live_dir(root)

    chosen: Path = default_dir
    finished = False
    if run and "/" not in run and (root / run).is_dir():
        chosen = root / run
        finished = run not in {r["name"] for r in sessions.values()}
    elif session and session in sessions:
        chosen = sessions[session]["path"]

    payload = build_live_payload(chosen, now=now)
    payload["session_state"] = (
        {"word": "Finished", "level": "unknown"}
        if finished
        else session_state(payload["health"], payload["state"])
    )
    payload["finished"] = finished
    payload["restart_marks"] = []
    if not finished:
        chain = restart_chain(runs, chosen)
        if len(chain) > 1:
            payload["series"], payload["restart_marks"] = chained_series(chain)
    payload["view"] = "runs" if runs_view else "session"

    older = finished_runs(runs)
    tabs: list[dict[str, Any]] = []
    for n, (market, latest) in enumerate(sessions.items(), start=1):
        active = not runs_view and not finished and chosen.name == latest["name"]
        state = payload["session_state"] if active else _quick_state(latest)
        tabs.append(
            {
                "key": market,
                "label": f"Ch {n} · {MARKET_NAMES.get(market, market)}",
                "detail": " · ".join(x for x in (latest["strategy"], latest["interval"]) if x),
                "state": state,
                "href": f"?session={market}",
                "title": latest["name"],
                "active": active,
            }
        )
    payload["tabs"] = tabs
    payload["finished_count"] = len(older)
    payload["finished_active"] = finished or runs_view
    if runs_view:
        payload["runs"] = older
    return payload
