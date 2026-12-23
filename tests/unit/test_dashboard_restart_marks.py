"""ALG-109: one equity trace across a supervised restart, with a mark where it happened."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from trading.dashboard.live_sessions import build_dashboard_payload

NOW = datetime(2026, 12, 21, 13, 40, tzinfo=UTC)


def _run(
    root: Path, name: str, started: str, bars: list[tuple[str, float]], *, mode: str = "systemd"
) -> None:
    d = root / name
    d.mkdir()
    (d / "launch.cmd").write_text("uv run trading paper --market crypto --interval 5m\n")
    (d / "launch.env").write_text(f"MODE={mode}\nSTARTED_UTC={started}\n")
    lines = [
        f"2026-12-21 {hhmm}  decision: (hold)  |  equity: ${eq:,.2f}  exposure: 1.0%"
        for hhmm, eq in bars
    ]
    (d / "paper_session.log").write_text("\n".join(lines) + "\n")
    last_hhmm = bars[-1][0]
    (d / "paper_state.json").write_text(
        f'{{"ts": "2026-12-21T{last_hhmm}:00+00:00", "equity": {bars[-1][1]}, "cash": 1.0, '
        '"exposure": 0.01, "halted": false, "positions": {}}'
    )


def _two_runs(root: Path, **second: str) -> None:
    _run(root, "a", "2026-12-21T07:50:00Z", [("07:55", 100.0), ("08:00", 99.0), ("08:05", 98.0)])
    _run(root, "b", "2026-12-21T08:07:00Z", [("08:10", 97.5), ("08:15", 97.0)], **second)


def test_a_supervised_restart_joins_the_traces_and_marks_the_seam(tmp_path: Path) -> None:
    _two_runs(tmp_path)
    payload = build_dashboard_payload(tmp_path, session="crypto", now=NOW)
    assert payload["out_dir"].endswith("b")
    assert [p["equity"] for p in payload["series"]] == [100.0, 99.0, 98.0, 97.5, 97.0]
    assert payload["restart_marks"] == [{"index": 3, "ts": "2026-12-21T08:07:00Z"}]


def test_a_single_run_has_no_marks(tmp_path: Path) -> None:
    _run(tmp_path, "a", "2026-12-21T07:50:00Z", [("07:55", 100.0), ("08:00", 99.0)])
    payload = build_dashboard_payload(tmp_path, session="crypto", now=NOW)
    assert payload["restart_marks"] == []
    assert len(payload["series"]) == 2


def test_an_unsupervised_start_is_not_assumed_to_be_a_restart(tmp_path: Path) -> None:
    _two_runs(tmp_path, mode="tmux")
    payload = build_dashboard_payload(tmp_path, session="crypto", now=NOW)
    assert payload["restart_marks"] == []
    assert len(payload["series"]) == 2


def test_a_long_gap_means_a_different_session(tmp_path: Path) -> None:
    _run(tmp_path, "a", "2026-12-20T07:50:00Z", [("07:55", 100.0)])
    (tmp_path / "a" / "paper_state.json").write_text(
        '{"ts": "2026-12-20T07:55:00+00:00", "equity": 100.0, "cash": 1.0, '
        '"exposure": 0.0, "halted": false, "positions": {}}'
    )
    _run(tmp_path, "b", "2026-12-21T08:07:00Z", [("08:10", 97.5)])
    payload = build_dashboard_payload(tmp_path, session="crypto", now=NOW)
    assert payload["restart_marks"] == []
    assert len(payload["series"]) == 1
