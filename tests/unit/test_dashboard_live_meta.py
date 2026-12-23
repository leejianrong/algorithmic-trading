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


_LOG = (
    "Warmup: primed 512 completed bar(s) 2026-12-19 13:10..2026-12-21 07:45 as history; "
    "no orders submitted for them (ADR-0042).\n"
    "2026-12-21 07:55  decision: target DOGE/USD 0%  |  fills: BUY 0.0217 BTC/USD @ 45966.3000; "
    "BUY 20606.8142 DOGE/USD @ 0.0485  |  equity: $99,856.51  exposure: 4.5%\n"
    "2026-12-21 08:00  decision: hold  |  fills: SELL 20555.2972 DOGE/USD @ 0.0483  |  "
    "equity: $99,850.77  exposure: 3.6%\n"
    "2026-12-21 08:05  decision: hold  |  equity: $99,842.51  exposure: 3.6%\n"
)


def test_series_carries_equity_and_fill_counts_per_bar(tmp_path: Path) -> None:
    (tmp_path / "paper_session.log").write_text(_LOG)
    payload = build_live_payload(tmp_path)
    assert [(p["ts"], p["buys"], p["sells"]) for p in payload["series"]] == [
        ("2026-12-21 07:55", 2, 0),
        ("2026-12-21 08:00", 0, 1),
        ("2026-12-21 08:05", 0, 0),
    ]
    assert payload["series"][0]["equity"] == 99856.51
    assert payload["bars"] == 3
    assert payload["primed_bars"] == 512


def test_filled_count_reads_the_live_outcome(tmp_path: Path) -> None:
    (tmp_path / "fill_divergence.csv").write_text(
        "live_outcome,realized_slippage_bps,modelled_slippage_bps\n"
        "filled,8.5,5.0\nfilled,16.4,5.0\nrejected,,\n"
    )
    dv = build_live_payload(tmp_path)["divergence"]
    assert dv["row_count"] == 3
    assert dv["filled_count"] == 2


def test_fills_rows_come_from_the_divergence_csv(tmp_path: Path) -> None:
    from trading.dashboard.live_payload import read_fills

    (tmp_path / "fill_divergence.csv").write_text(
        "submitted_at,symbol,side,reference_price,live_outcome,live_ts,live_qty,live_price,"
        "realized_slippage_bps,modelled_slippage_bps\n"
        "2026-12-21T07:55:20+00:00,BTC/USD,buy,45927.472,filled,2026-12-21T07:55:00+00:00,"
        "0.021746,45966.3,8.45,5.0\n"
        "2026-12-21T08:00:20+00:00,DOGE/USD,sell,0.0484,rejected,,,,,\n"
    )
    fills = read_fills(tmp_path)
    assert fills[0] == {
        "ts": "2026-12-21T07:55:00+00:00",
        "symbol": "BTC/USD",
        "side": "buy",
        "outcome": "filled",
        "qty": 0.021746,
        "price": 45966.3,
        "quote": 45927.472,
        "slippage_bps": 8.45,
        "modelled_bps": 5.0,
    }
    assert fills[1]["outcome"] == "rejected" and fills[1]["price"] is None
    assert read_fills(tmp_path / "nowhere") == []


def test_decision_text_names_trades_clamps_and_rejections() -> None:
    from trading.dashboard.live_payload import decision_text, parse_log_line

    line = (
        "2026-12-21 08:00  decision: target LINK/USD 10%  |  fills: SELL 20555.2972 DOGE/USD @ "
        "0.0483  |  CLAMP LINK/USD→127.1579 (clamped 1208.000456→127.157943: position cap 1%)  |  "
        "REJECT BUY CAT (rejected: gross exposure cap 100%)  |  equity: $99,850.77  exposure: 3.6%"
    )
    point = parse_log_line(line)
    assert point is not None
    text = decision_text(point)
    assert "Sold DOGE" in text
    assert "Clamped LINK" in text and "position cap 1%" in text
    assert "Rejected buy CAT (gross exposure cap 100%)" in text


def test_a_quiet_bar_reads_hold_and_decisions_are_newest_first(tmp_path: Path) -> None:
    (tmp_path / "paper_session.log").write_text(_LOG)
    decisions = build_live_payload(tmp_path)["decisions"]
    assert [d["ts"] for d in decisions] == [
        "2026-12-21 08:05",
        "2026-12-21 08:00",
        "2026-12-21 07:55",
    ]
    assert decisions[0]["text"] == "Hold"
    assert decisions[2]["text"] == "Bought BTC, DOGE"
