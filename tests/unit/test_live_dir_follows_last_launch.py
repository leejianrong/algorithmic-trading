"""A live view pointed at the out root follows the latest run (ALG-51 follow-up)."""

from __future__ import annotations

from pathlib import Path

from trading.dashboard.live_payload import resolve_live_dir


def test_a_plain_session_dir_is_used_as_given(tmp_path: Path) -> None:
    assert resolve_live_dir(tmp_path) == tmp_path


def test_an_out_root_resolves_to_the_run_it_points_at(tmp_path: Path) -> None:
    run = tmp_path / "run-1"
    (tmp_path / ".last-launch").write_text(f"{run}\n")
    assert resolve_live_dir(tmp_path) == run


def test_a_restart_is_picked_up_without_relaunching_the_viewer(tmp_path: Path) -> None:
    first, second = tmp_path / "run-1", tmp_path / "run-2"
    (tmp_path / ".last-launch").write_text(str(first))
    assert resolve_live_dir(tmp_path) == first
    (tmp_path / ".last-launch").write_text(str(second))
    assert resolve_live_dir(tmp_path) == second


def test_an_empty_pointer_falls_back_to_the_dir(tmp_path: Path) -> None:
    (tmp_path / ".last-launch").write_text("\n")
    assert resolve_live_dir(tmp_path) == tmp_path
