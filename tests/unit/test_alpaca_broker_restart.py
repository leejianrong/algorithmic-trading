"""A restarted session adopts the orders its predecessor left working (ADR-0091)."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from trading.brokers.alpaca import AlpacaBroker
from trading.clock import FakeClock
from trading.data.alpaca_client import FakeAlpacaClient
from trading.types import Order, Side


def _clock() -> FakeClock:
    return FakeClock(datetime(2026, 1, 2, 21, 0, tzinfo=UTC))


def _parked_client() -> FakeAlpacaClient:
    client = FakeAlpacaClient(cash=10_000.0, auto_fill=False)
    client.set_price("AAA", 100.0)
    return client


def test_a_new_broker_sees_the_order_a_dead_one_left_working() -> None:
    client = _parked_client()
    AlpacaBroker(client, clock=_clock()).submit(Order("AAA", Side.BUY, 10))  # then "crash"

    restarted = AlpacaBroker(client, clock=_clock())

    assert len(restarted.pending_order_ids) == 1
    assert restarted.in_flight("AAA") == pytest.approx(10.0)


def test_the_restarted_broker_does_not_send_the_same_intent_again() -> None:
    client = _parked_client()
    AlpacaBroker(client, clock=_clock()).submit(Order("AAA", Side.BUY, 10))
    restarted = AlpacaBroker(client, clock=_clock())

    restarted.submit(Order("AAA", Side.BUY, 10))

    assert len(client.list_open_orders()) == 1
    assert len(restarted.rejections) == 1
    assert "still working" in restarted.rejections[0][1]


def test_an_adopted_order_settles_like_any_other() -> None:
    client = _parked_client()
    AlpacaBroker(client, clock=_clock()).submit(Order("AAA", Side.BUY, 10))
    restarted = AlpacaBroker(client, clock=_clock())
    (order_id,) = restarted.pending_order_ids
    client.fill_order(order_id)

    fills = restarted.on_bar({})

    assert [f.symbol for f in fills] == ["AAA"]
    assert fills[0].qty == pytest.approx(10.0)
    assert restarted.pending_order_ids == ()
    assert restarted.in_flight("AAA") == 0.0


def test_a_settled_order_is_not_adopted() -> None:
    client = FakeAlpacaClient(cash=10_000.0)  # auto_fill: settles at once
    client.set_price("AAA", 100.0)
    AlpacaBroker(client, clock=_clock()).submit(Order("AAA", Side.BUY, 10))

    assert AlpacaBroker(client, clock=_clock()).pending_order_ids == ()
