"""The crypto buy-and-hold benchmark must invest on day one, not weeks late (ALG-127).

``INVESTED_WEIGHT`` leaves 20 bps of headroom. Crypto fills cost 30-60 bps a side, so the first
order overshot the cash, was rejected, and was retried every bar until a gap-down made room: the
same BTC+ETH hold returned +91%, +149% or +126% depending on the fee setting.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from trading.broker import SimulatedBroker
from trading.config import CostConfig, RiskConfig
from trading.data.fake import FakeAdapter
from trading.engine import Engine
from trading.risk import Guardrails
from trading.strategies.buy_and_hold import INVESTED_WEIGHT, BuyAndHold, buy_and_hold_for
from trading.types import Bar, Portfolio

START = datetime(2024, 1, 1, tzinfo=UTC)


def _flat_bars(symbol: str, n: int = 12) -> list[Bar]:
    return [
        Bar(symbol, START + timedelta(days=i), 100.0, 100.0, 100.0, 100.0, 1_000) for i in range(n)
    ]


def _run(strategy: BuyAndHold, costs: CostConfig):  # type: ignore[no-untyped-def]
    bars = _flat_bars("AAA") + _flat_bars("BBB")
    broker = SimulatedBroker(Portfolio(cash=1_000.0), costs)
    engine = Engine(FakeAdapter(bars), broker, Guardrails(RiskConfig.unlimited()))
    result = engine.run(strategy, ["AAA", "BBB"], START, START + timedelta(days=30))
    return result, broker


def test_headroom_is_unchanged_for_equity_costs() -> None:
    assert buy_and_hold_for(CostConfig.equity()).weight == INVESTED_WEIGHT


def test_headroom_covers_a_crypto_fee_plus_slippage() -> None:
    weight = buy_and_hold_for(CostConfig.crypto(taker_fee_bps=55.0)).weight
    assert weight == pytest.approx(1 - 2 * 60 / 10_000)  # 60 bps a side, doubled for margin


def test_a_cost_aware_benchmark_enters_on_the_first_fill_bar_with_no_rejection() -> None:
    costs = CostConfig.crypto(taker_fee_bps=55.0)
    result, broker = _run(buy_and_hold_for(costs), costs)
    assert not broker.rejections
    assert {f.symbol for _, f in result.fills} == {"AAA", "BBB"}
    assert min(ts for ts, _ in result.fills) == START + timedelta(days=1)


def test_the_plain_default_still_rejects_on_a_costly_venue_which_is_why_the_cli_swaps_it() -> None:
    # Pins the defect this card fixes: without the cost-aware headroom, flat prices never make
    # room, so the entry is rejected on every bar and the benchmark stays in cash.
    costs = CostConfig.crypto(taker_fee_bps=55.0)
    result, broker = _run(BuyAndHold(), costs)
    assert {f.symbol for _, f in result.fills} != {"AAA", "BBB"}  # a leg never invests
    assert len(broker.rejections) > 6
