"""ALG-64: a live session's result.json records its warmup (ADR-0042 follow-up).

Additive and omitted-not-null: a backtest, or a `--once` replay (which never warms
up), keeps its exact bytes. `RESULT_SCHEMA_VERSION` stays 1.
"""

from __future__ import annotations

from datetime import UTC, datetime

from trading.engine import BacktestResult, EquityPoint
from trading.report import RESULT_SCHEMA_VERSION, result_to_dict, warmup_block
from trading.types import Portfolio


def _result() -> BacktestResult:
    ts = datetime(2026, 1, 5, tzinfo=UTC)
    return BacktestResult(
        symbols=["AAA"],
        starting_cash=1_000.0,
        equity_curve=[EquityPoint(ts=ts, equity=1_000.0, exposure=0.0)],
        final_portfolio=Portfolio(cash=1_000.0),
    )


def test_warmup_block_records_count_and_span() -> None:
    first = datetime(2026, 1, 2, 14, 30, tzinfo=UTC)
    last = datetime(2026, 1, 2, 20, 55, tzinfo=UTC)
    assert warmup_block(77, (first, last)) == {
        "bars": 77,
        "first": first.isoformat(),
        "last": last.isoformat(),
    }


def test_an_empty_warmup_says_so_without_a_span() -> None:
    assert warmup_block(0, None) == {"bars": 0}


def test_result_json_omits_the_key_unless_supplied() -> None:
    assert "warmup" not in result_to_dict(_result(), mode="paper")


def test_result_json_carries_it_when_supplied_and_stays_schema_1() -> None:
    block = {"bars": 12}
    payload = result_to_dict(_result(), mode="paper", warmup=block)
    assert payload["warmup"] == block
    assert payload["schema_version"] == RESULT_SCHEMA_VERSION == 1
