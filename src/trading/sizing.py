"""Target-weight sizing: turn strategy intent into concrete orders (ADR-0007).

A strategy may emit a :class:`~trading.types.TargetWeight` ("hold 20% of equity in
AAPL") instead of a raw order. The sizing layer resolves that against the current
portfolio: desired shares = ``weight * equity / price``, and the order is the
*delta* from what's already held (a rebalance). Shares are fractional (ADR-0011),
rounded to a fixed precision, and dust deltas are dropped.

Sizing is pure target-weight — realized position value equals ``weight * equity``,
so weights mean what they say. It does not reserve for costs or cap exposure; a
strategy that targets ~100% should leave a little headroom (buys fill at the next
open plus slippage), and the exposure cap that enforces this arrives with the
guardrails in V3 (ADR-0009).
"""

from __future__ import annotations

from collections.abc import Callable

from trading.types import Order, Portfolio, Side, TargetWeight

# Shares are rounded to this many decimals; deltas smaller than one unit at this
# precision are dropped as dust rather than emitting a no-op order.
SHARE_PRECISION = 6
_DUST = 10.0**-SHARE_PRECISION
_EXIT_NOISE = 1e-12  # above float noise, below any real quantity step


def size(
    intents: list[Order | TargetWeight],
    portfolio: Portfolio,
    prices: dict[str, float],
    in_flight: Callable[[str], float] | None = None,
) -> list[Order]:
    """Resolve a bar's intents into orders against ``portfolio`` at ``prices``.

    ``in_flight(symbol)`` is the signed quantity already submitted and unsettled; a
    target is sized against ``held + in_flight`` so a parked order is never
    regenerated (ALG-43). ``None`` means nothing is outstanding.

    All target weights size against the *same* pre-trade equity snapshot, so a
    multi-symbol rebalance is computed consistently. ``prices`` are the
    decision-bar closes (never the future); the resulting orders fill on the next
    bar (ADR-0001).
    """
    equity = portfolio.equity(prices)
    orders: list[Order] = []

    for intent in intents:
        if isinstance(intent, Order):
            orders.append(intent)
            continue

        order = _size_one(intent, portfolio, prices, equity, in_flight)
        if order is not None:
            orders.append(order)

    return orders


def _size_one(
    target: TargetWeight,
    portfolio: Portfolio,
    prices: dict[str, float],
    equity: float,
    in_flight: Callable[[str], float] | None = None,
) -> Order | None:
    price = prices.get(target.symbol)
    if price is None:
        raise ValueError(f"cannot size {target.symbol!r}: no price this bar")
    if price <= 0:
        raise ValueError(f"cannot size {target.symbol!r}: non-positive price {price}")

    desired = target.weight * equity / price
    held = portfolio.position(target.symbol).qty
    current = held + (in_flight(target.symbol) if in_flight is not None else 0.0)
    delta = round(desired - current, SHARE_PRECISION)

    # A full exit sells exactly what is held. Rounding to SHARE_PRECISION can push
    # the order a hair *past* a holding that has more decimals than the equity
    # convention (crypto trades to 9), which the broker then refuses as an oversell
    # and the strategy silently stays long; it also drops a sub-dust residue the
    # position can then never leave (ADR-0058 section 8, ALG-89). The tolerance
    # keeps float noise on an equity holding (0.1 + 0.2) on the old rounding path,
    # so equity output is byte-identical.
    if target.weight <= 0.0 and current > 0.0 and abs(-delta - current) > _EXIT_NOISE:
        return Order(target.symbol, Side.SELL, current)

    if delta > _DUST:
        return Order(target.symbol, Side.BUY, delta)
    if delta < -_DUST:
        # Never sell more than is actually held: a pending buy is not yet shares.
        qty = min(-delta, held)
        return Order(target.symbol, Side.SELL, qty) if qty > _DUST else None
    return None
