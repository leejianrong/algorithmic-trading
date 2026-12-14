"""The sizer nets in-flight quantity so a parked order is not regenerated (ALG-43)."""

from __future__ import annotations

from datetime import UTC, datetime

from trading.broker import SimulatedBroker
from trading.sizing import size
from trading.types import Bar, Order, Portfolio, Side, TargetWeight


def _bar(symbol: str, price: float = 100.0) -> Bar:
    ts = datetime(2024, 1, 2, tzinfo=UTC)
    return Bar(symbol, ts, price, price, price, price, 1_000)


def test_pending_buy_is_not_regenerated() -> None:
    pf = Portfolio(cash=10_000.0)
    prices = {"AAA": 100.0}
    first = size([TargetWeight("AAA", 0.5)], pf, prices)
    assert first == [Order("AAA", Side.BUY, 50.0)]
    # Same target, same flat portfolio, but the 50 shares are parked at the venue.
    assert size([TargetWeight("AAA", 0.5)], pf, prices, lambda s: 50.0) == []


def test_partial_in_flight_orders_only_the_remainder() -> None:
    pf = Portfolio(cash=10_000.0)
    out = size([TargetWeight("AAA", 0.5)], pf, {"AAA": 100.0}, lambda s: 20.0)
    assert out == [Order("AAA", Side.BUY, 30.0)]


def test_exit_never_sells_more_than_held_while_a_buy_is_pending() -> None:
    pf = Portfolio(cash=10_000.0)  # flat; a buy of 5 is pending
    assert size([TargetWeight("AAA", 0.0)], pf, {"AAA": 100.0}, lambda s: 5.0) == []


def test_default_is_unchanged() -> None:
    pf = Portfolio(cash=10_000.0)
    assert size([TargetWeight("AAA", 0.5)], pf, {"AAA": 100.0}, None) == size(
        [TargetWeight("AAA", 0.5)], pf, {"AAA": 100.0}
    )


def test_simulated_broker_reports_what_it_has_queued_for_a_barless_symbol() -> None:
    broker = SimulatedBroker(Portfolio(cash=10_000.0))
    broker.submit(Order("AAA", Side.BUY, 10.0))
    broker.submit(Order("AAA", Side.SELL, 4.0))
    assert broker.in_flight("AAA") == 6.0
    assert broker.in_flight("BBB") == 0.0
    broker.on_bar({"BBB": _bar("BBB")})  # AAA has no bar: stays queued
    assert broker.in_flight("AAA") == 6.0
    broker.on_bar({"AAA": _bar("AAA")})
    assert broker.in_flight("AAA") == 0.0
