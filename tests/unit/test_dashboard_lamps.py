"""ALG-107: the lamp panel's words and details for the design's failure states."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from trading.dashboard.live_health import build_health, build_lamps

NOW = datetime(2026, 12, 21, 13, 40, tzinfo=UTC)
STATE = {"ts": "2026-12-21T13:35:00+00:00", "equity": 99_900.0, "halted": False}


def _lamps(tmp_path: Path, **over: Any) -> dict[str, dict[str, str]]:
    proc = tmp_path / "proc"
    proc.mkdir(exist_ok=True)
    args: dict[str, Any] = {
        "meta": {"market": "crypto", "interval": "5m", "pid": None, "started_utc": None},
        "state": STATE,
        "series": [{"equity": 100_000.0}, {"equity": 99_900.0}],
        "rejections": 0,
        "fills": [],
        "divergence": None,
        "max_drawdown": 0.20,
        "now": NOW,
        "proc_root": proc,
    }
    args.update(over)
    health = build_health(tmp_path / "run", **args)
    return {lamp["name"]: lamp for lamp in build_lamps(health)}


def _alive(tmp_path: Path, pid: int = 8121) -> dict[str, Any]:
    d = tmp_path / "proc" / str(pid)
    d.mkdir(parents=True, exist_ok=True)
    (d / "cmdline").write_bytes(b"python\0trading\0paper\0")
    return {"market": "crypto", "interval": "5m", "pid": pid, "started_utc": "2026-12-21T13:31:00Z"}


def test_there_are_six_lamps_in_a_fixed_order(tmp_path: Path) -> None:
    assert list(_lamps(tmp_path)) == ["Process", "Bars", "Halt", "Rejections", "Restarts", "Cost"]


def test_healthy_session(tmp_path: Path) -> None:
    lamps = _lamps(tmp_path, meta=_alive(tmp_path))
    assert (lamps["Process"]["level"], lamps["Process"]["state"]) == ("ok", "Alive")
    assert lamps["Process"]["detail"] == "pid 8121 · since 13:31"
    assert lamps["Bars"]["detail"] == "13:35 UTC · next 5:00"
    assert lamps["Halt"]["detail"] == "0.1% from peak"


def test_halted_session_says_a_restart_clears_it(tmp_path: Path) -> None:
    state = {"ts": "2026-12-21T13:35:00+00:00", "equity": 95_900.0, "halted": True}
    lamps = _lamps(
        tmp_path,
        meta=_alive(tmp_path),
        state=state,
        series=[{"equity": 100_000.0}, {"equity": 95_900.0}],
    )
    assert (lamps["Halt"]["level"], lamps["Halt"]["state"]) == ("bad", "Latched")
    assert lamps["Halt"]["detail"] == "drawdown 4.1% · exits only · a restart clears it"


def test_gave_up_after_repeated_crashes(tmp_path: Path) -> None:
    root = tmp_path
    for i, hh in enumerate(("12:00", "12:20", "12:40")):
        d = root / f"r{i}"
        d.mkdir()
        (d / "launch.cmd").write_text("uv run trading paper --market crypto\n")
        (d / "launch.env").write_text(f"STARTED_UTC=2026-12-21T{hh}:00Z\n")
        (d / "launch.env").write_text(f"STARTED_UTC=2026-12-21T{hh}:00Z\nPID=9{i}\n")
    meta = {"market": "crypto", "interval": "5m", "pid": 92, "started_utc": "2026-12-21T12:40:00Z"}
    (root / "proc").mkdir()
    health = build_health(
        root / "r2",
        meta=meta,
        state={"ts": "2026-12-21T12:45:00+00:00", "equity": 99_900.0, "halted": False},
        series=[{"equity": 100_000.0}],
        rejections=0,
        fills=[],
        divergence=None,
        max_drawdown=0.2,
        now=NOW + timedelta(minutes=25),
        proc_root=root / "proc",
    )
    lamps = {lamp["name"]: lamp for lamp in build_lamps(health)}
    assert (lamps["Process"]["level"], lamps["Process"]["state"]) == ("bad", "Down")
    assert lamps["Process"]["detail"] == "pid 92 not running"
    assert (lamps["Bars"]["level"], lamps["Bars"]["state"]) == ("bad", "Stale")
    assert lamps["Bars"]["detail"].startswith("12:45 UTC · ")
    assert (lamps["Restarts"]["level"], lamps["Restarts"]["state"]) == ("watch", "Watch")
    assert lamps["Halt"]["level"] == lamps["Rejections"]["level"] == "unknown"
    assert lamps["Cost"]["level"] == "unknown"


def test_every_lamp_has_a_tip_and_no_sentence_on_the_surface(tmp_path: Path) -> None:
    for lamp in _lamps(tmp_path).values():
        assert lamp["tip"].endswith(".")
        assert not lamp["detail"].endswith(".")
        assert len(lamp["detail"].split()) <= 9
