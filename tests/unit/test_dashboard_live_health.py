"""ALG-106: session health facts and levels for the dashboard's lamps."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from trading.dashboard.live_health import (
    build_health,
    interval_seconds,
    process_alive,
    us_equity_open,
)

NOW = datetime(2026, 12, 21, 13, 40, tzinfo=UTC)  # a Monday, 08:40 ET
CRYPTO = {"market": "crypto", "interval": "5m", "pid": None, "started_utc": None}


def _health(tmp_path: Path, **over: Any) -> dict[str, Any]:
    args: dict[str, Any] = {
        "meta": CRYPTO,
        "state": {"ts": "2026-12-21T13:35:00+00:00", "equity": 99_000.0, "halted": False},
        "series": [{"equity": 100_000.0}, {"equity": 99_000.0}],
        "rejections": 0,
        "fills": [],
        "divergence": None,
        "max_drawdown": 0.20,
        "now": NOW,
        "proc_root": tmp_path / "proc",
    }
    args.update(over)
    return build_health(tmp_path / "run", **args)


def test_interval_seconds() -> None:
    assert interval_seconds("5m") == 300
    assert interval_seconds("1h") == 3600
    assert interval_seconds("weekly") is None
    assert interval_seconds(None) is None


def test_process_alive_reads_proc_and_guards_pid_reuse(tmp_path: Path) -> None:
    proc = tmp_path / "proc"
    (proc / "10").mkdir(parents=True)
    (proc / "10" / "cmdline").write_bytes(b"python\0-m\0trading\0paper\0")
    (proc / "11").mkdir()
    (proc / "11" / "cmdline").write_bytes(b"sleep\0100\0")
    assert process_alive(10, proc) is True
    assert process_alive(11, proc) is False  # pid reused by something else
    assert process_alive(12, proc) is False
    assert process_alive(None, proc) is None
    assert process_alive(10, tmp_path / "no-procfs") is None


def test_bars_flow_then_run_late_then_go_stale(tmp_path: Path) -> None:
    # last bar 13:35 -> next completes 13:45; at 13:40 that is 5 minutes away.
    ok = _health(tmp_path)["bars"]
    assert (ok["level"], ok["state"], ok["next_in_s"]) == ("ok", "flowing", 300)
    late = _health(tmp_path, now=NOW + timedelta(minutes=8))["bars"]  # 13:48, 3 min overdue
    assert (late["level"], late["state"]) == ("watch", "late")
    stale = _health(tmp_path, now=NOW + timedelta(minutes=31))["bars"]
    assert (stale["level"], stale["state"]) == ("bad", "stale")


def test_equity_session_is_asleep_not_stale_while_the_venue_is_shut(tmp_path: Path) -> None:
    meta = {**CRYPTO, "market": "us_equity"}
    night = datetime(2026, 12, 21, 3, 0, tzinfo=UTC)
    bars = _health(tmp_path, meta=meta, now=night)["bars"]
    assert (bars["level"], bars["state"]) == ("ok", "asleep")
    assert us_equity_open(datetime(2026, 12, 21, 15, 0, tzinfo=UTC))
    assert not us_equity_open(datetime(2026, 12, 19, 15, 0, tzinfo=UTC))  # Saturday


def test_a_dead_process_turns_the_data_lamps_unknown(tmp_path: Path) -> None:
    (tmp_path / "proc").mkdir()
    meta = {**CRYPTO, "pid": 999}
    h = _health(tmp_path, meta=meta)
    assert h["process"]["level"] == "bad"
    assert h["halt"]["level"] == "unknown"
    assert h["rejections"]["level"] == "unknown"
    assert h["cost"]["level"] == "unknown"


def test_halt_levels_follow_the_drawdown_limit(tmp_path: Path) -> None:
    assert _health(tmp_path)["halt"]["level"] == "ok"  # 1% of a 20% limit
    deep = _health(
        tmp_path,
        series=[{"equity": 100_000.0}, {"equity": 84_000.0}],
        state={"ts": "2026-12-21T13:35:00+00:00", "equity": 84_000.0, "halted": False},
    )
    assert deep["halt"]["level"] == "watch"  # 16% >= 75% of 20%
    halted = _health(
        tmp_path, state={"ts": "2026-12-21T13:35:00+00:00", "equity": 79_000.0, "halted": True}
    )
    assert (halted["halt"]["level"], halted["halt"]["state"]) == ("bad", "latched")


def test_rejections_count_guardrail_and_venue(tmp_path: Path) -> None:
    h = _health(tmp_path, rejections=2, fills=[{"outcome": "filled"}, {"outcome": "rejected"}])
    assert h["rejections"] == {"level": "watch", "guardrail": 2, "venue": 1}
    assert _health(tmp_path)["rejections"]["level"] == "ok"


def test_cost_needs_a_sufficient_sample_and_compares_to_the_model(tmp_path: Path) -> None:
    def div(mean: float, ok: bool) -> dict[str, Any]:
        return {
            "mean_realized_slippage_bps": mean,
            "mean_modelled_slippage_bps": 5.0,
            "sufficient_sample": ok,
        }

    assert _health(tmp_path, divergence=div(16.6, False))["cost"]["level"] == "unknown"
    assert _health(tmp_path, divergence=div(6.0, True))["cost"]["level"] == "ok"
    assert _health(tmp_path, divergence=div(16.6, True))["cost"]["level"] == "watch"
    assert _health(tmp_path, divergence=div(25.0, True))["cost"]["level"] == "bad"


def test_restarts_count_todays_runs_beyond_the_first(tmp_path: Path) -> None:
    root = tmp_path
    for name, started in (
        ("a", "2026-12-21T07:50:00Z"),
        ("b", "2026-12-21T08:10:00Z"),
        ("c", "2026-12-20T09:00:00Z"),
    ):
        d = root / name
        d.mkdir()
        (d / "launch.cmd").write_text("uv run trading paper --market crypto\n")
        (d / "launch.env").write_text(f"STARTED_UTC={started}\n")
    meta = {**CRYPTO, "started_utc": "2026-12-21T08:10:00Z"}
    h = build_health(
        root / "b",
        meta=meta,
        state=None,
        series=[],
        rejections=0,
        fills=[],
        divergence=None,
        max_drawdown=0.2,
        now=NOW,
        proc_root=tmp_path / "proc",
    )
    assert h["restarts"]["today"] == 1 and h["restarts"]["level"] == "watch"


def test_payload_carries_health_and_never_raises_on_an_empty_dir(tmp_path: Path) -> None:
    from trading.dashboard.live_payload import build_live_payload

    health = build_live_payload(tmp_path, now=NOW)["health"]
    assert health["process"]["level"] == "unknown"
    assert health["bars"]["state"] == "waiting"
    assert set(health) >= {"process", "bars", "halt", "rejections", "restarts", "cost"}
