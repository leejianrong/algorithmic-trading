"""ALG-102: the live payload carries what the launcher recorded about the run."""

from __future__ import annotations

from pathlib import Path

from trading.dashboard.live_payload import build_live_payload, read_launch_meta
from trading.dashboard.live_view import render_live_html

_CMD = (
    "  dopbase run algorithmic-trading/paper -- uv run trading paper --strategy sma_crossover "
    "--symbols @crypto10 --interval 5m --market crypto --source alpaca --broker alpaca --live "
    "--divergence --out results/paper/x --max-position 0.01 \n"
)


def test_reads_market_strategy_interval_cap_and_pid(tmp_path: Path) -> None:
    (tmp_path / "launch.cmd").write_text(_CMD)
    (tmp_path / "launch.env").write_text(
        "MODE=systemd\nPID=6579\nSTARTED_UTC=2026-12-21T07:54:11Z\n"
    )
    meta = read_launch_meta(tmp_path)
    assert meta["market"] == "crypto"
    assert meta["strategy"] == "sma_crossover"
    assert meta["interval"] == "5m"
    assert meta["max_position"] == 0.01
    assert meta["supervised"] is True
    assert meta["pid"] == 6579
    assert meta["started_utc"] == "2026-12-21T07:54:11Z"


def test_missing_launch_files_degrade_to_none(tmp_path: Path) -> None:
    meta = read_launch_meta(tmp_path)
    assert meta["market"] is None
    assert meta["strategy"] is None
    assert meta["pid"] is None
    assert meta["supervised"] is False


def test_equity_is_the_default_market_when_the_flag_is_absent(tmp_path: Path) -> None:
    (tmp_path / "launch.cmd").write_text("uv run trading paper --strategy sma_crossover\n")
    assert read_launch_meta(tmp_path)["market"] == "us_equity"


def test_payload_includes_meta_and_page_has_a_tab_slot(tmp_path: Path) -> None:
    (tmp_path / "launch.cmd").write_text(_CMD)
    payload = build_live_payload(tmp_path)
    assert payload["meta"]["market"] == "crypto"
    page = render_live_html(payload)
    assert 'id="tabs"' in page
    assert "Paper desk" in page


def test_helpers_are_defined_before_the_first_render() -> None:
    """The renderer runs on load, so `labelTip` must already exist (regression)."""
    page = render_live_html({"out_dir": "x", "state": None, "chart": None})
    assert page.index("function labelTip") < page.index("function renderTabs")
