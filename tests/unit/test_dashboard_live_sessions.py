"""ALG-108: several live sessions, and earlier runs, behind one dashboard."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from trading.dashboard.live_sessions import (
    build_dashboard_payload,
    discover,
    latest_per_market,
)

NOW = datetime(2026, 12, 21, 13, 40, tzinfo=UTC)


def _run(root: Path, name: str, market: str, started: str, equity: float = 100_000.0) -> Path:
    d = root / name
    d.mkdir()
    (d / "launch.cmd").write_text(
        f"uv run trading paper --strategy sma_crossover --interval 5m --market {market}\n"
    )
    (d / "launch.env").write_text(f"MODE=systemd\nSTARTED_UTC={started}\n")
    (d / "paper_state.json").write_text(
        f'{{"ts": "2026-12-21T13:35:00+00:00", "equity": {equity}, "cash": 1.0, '
        '"exposure": 0.0, "halted": false, "positions": {}}'
    )
    return d


def _root(tmp_path: Path) -> Path:
    _run(tmp_path, "r1", "crypto", "2026-12-21T07:50:00Z", 99_000.0)
    _run(tmp_path, "r2", "crypto", "2026-12-21T08:10:00Z", 99_500.0)
    _run(tmp_path, "r3", "us_equity", "2026-12-21T07:20:00Z", 98_000.0)
    (tmp_path / ".last-launch").write_text(str(tmp_path / "r2"))
    return tmp_path


def test_the_newest_run_of_each_market_is_a_session(tmp_path: Path) -> None:
    runs = discover(_root(tmp_path))
    assert [r["name"] for r in runs] == ["r2", "r1", "r3"]
    latest = latest_per_market(runs)
    assert list(latest) == ["crypto", "us_equity"]
    assert latest["crypto"]["name"] == "r2"


def test_default_view_is_the_run_last_launch_points_at_with_one_tab_per_market(
    tmp_path: Path,
) -> None:
    payload = build_dashboard_payload(_root(tmp_path), now=NOW)
    assert payload["out_dir"].endswith("r2")
    assert [t["label"] for t in payload["tabs"]] == ["Ch 1 · Crypto", "Ch 2 · US equity"]
    assert [t["active"] for t in payload["tabs"]] == [True, False]
    assert payload["finished_count"] == 1
    assert payload["finished"] is False


def test_session_param_switches_to_that_markets_newest_run(tmp_path: Path) -> None:
    payload = build_dashboard_payload(_root(tmp_path), session="us_equity", now=NOW)
    assert payload["out_dir"].endswith("r3")
    assert [t["active"] for t in payload["tabs"]] == [False, True]


def test_an_older_run_opens_as_finished_with_no_live_state(tmp_path: Path) -> None:
    payload = build_dashboard_payload(_root(tmp_path), run="r1", now=NOW)
    assert payload["out_dir"].endswith("r1")
    assert payload["finished"] is True
    assert payload["session_state"]["word"] == "Finished"
    assert not any(t["active"] for t in payload["tabs"])


def test_runs_view_lists_earlier_runs_with_last_equity(tmp_path: Path) -> None:
    payload = build_dashboard_payload(_root(tmp_path), runs_view=True, now=NOW)
    assert payload["view"] == "runs"
    assert [(r["name"], r["equity"]) for r in payload["runs"]] == [("r1", 99_000.0)]


def test_run_param_cannot_escape_the_out_root(tmp_path: Path) -> None:
    root = _root(tmp_path)
    payload = build_dashboard_payload(root, run="../etc", now=NOW)
    assert payload["out_dir"].endswith("r2")  # ignored, falls back to the default


def test_a_single_run_dir_still_works_as_before(tmp_path: Path) -> None:
    d = _run(tmp_path, "only", "crypto", "2026-12-21T07:50:00Z")
    payload = build_dashboard_payload(d, now=NOW)
    assert payload["out_dir"] == str(d)
    assert payload["tabs"] == []
