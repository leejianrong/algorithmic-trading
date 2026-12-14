"""Property-based invariants for ``Portfolio.apply_fill`` (ALG-29, ADR-0006/0011).

Random fill sequences instead of hand-built fixtures: whatever order the fills
arrive in, accounting must conserve value, never go short, and fail loudly.
"""

from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from trading.types import SHARE_EPS, Fill, Portfolio, Side

SYMBOLS = ["AAA", "BBB", "CCC"]
_qty = st.floats(min_value=0.01, max_value=1_000, allow_nan=False)
_price = st.floats(min_value=0.5, max_value=1_000, allow_nan=False)
_fee = st.floats(min_value=0.0, max_value=5.0, allow_nan=False)
_fills = st.lists(
    st.builds(
        Fill,
        symbol=st.sampled_from(SYMBOLS),
        side=st.sampled_from(list(Side)),
        qty=_qty,
        price=_price,
        commission=_fee,
    ),
    max_size=40,
)


def _apply_valid(fills: list[Fill]) -> tuple[Portfolio, float, float]:
    """Apply fills, skipping oversells; return (portfolio, start cash, total fees)."""
    pf = Portfolio(cash=1e9)
    start, fees = pf.cash, 0.0
    for fill in fills:
        if fill.side is Side.SELL and fill.qty > pf.position(fill.symbol).qty + SHARE_EPS:
            with pytest.raises(ValueError):
                pf.apply_fill(fill)
            continue
        pf.apply_fill(fill)
        fees += fill.commission
    return pf, start, fees


@given(_fills)
def test_never_short(fills: list[Fill]) -> None:
    pf, _, _ = _apply_valid(fills)
    assert all(p.qty > SHARE_EPS for p in pf.positions.values())


@given(_fills)
def test_cash_ledger_balances(fills: list[Fill]) -> None:
    """Cash equals start minus net purchases minus fees, and held quantity equals
    net signed fills, both tracked independently of ``apply_fill``."""
    pf, start, fees = _apply_valid(fills)
    net_cash = 0.0
    net_qty = dict.fromkeys(SYMBOLS, 0.0)
    replay = Portfolio(cash=0.0)
    for fill in fills:
        if fill.side is Side.SELL and fill.qty > replay.position(fill.symbol).qty + SHARE_EPS:
            continue
        replay.apply_fill(fill)
        sign = 1 if fill.side is Side.BUY else -1
        net_cash += sign * fill.qty * fill.price
        net_qty[fill.symbol] += sign * fill.qty
    assert pf.cash == pytest.approx(start - net_cash - fees, rel=1e-9, abs=1e-3)
    for sym in SYMBOLS:
        assert pf.position(sym).qty == pytest.approx(net_qty[sym], abs=1e-6)


@given(_fills)
def test_equity_is_cash_plus_marked_positions(fills: list[Fill]) -> None:
    pf, _, _ = _apply_valid(fills)
    prices = {s: 100.0 for s in SYMBOLS}
    expected = pf.cash + sum(p.qty * 100.0 for p in pf.positions.values())
    assert pf.equity(prices) == pytest.approx(expected)


@given(_fills, _price)
def test_round_trip_costs_only_fees(fills: list[Fill], price: float) -> None:
    """Flatten everything at one price after buying at the same price: cash change
    is exactly minus the fees."""
    pf = Portfolio(cash=1e9)
    fees = 0.0
    for fill in fills:
        buy = Fill(fill.symbol, Side.BUY, fill.qty, price, fill.commission)
        pf.apply_fill(buy)
        fees += buy.commission
    for sym, pos in list(pf.positions.items()):
        sell = Fill(sym, Side.SELL, pos.qty, price, 0.0)
        pf.apply_fill(sell)
    assert not pf.positions
    assert pf.cash == pytest.approx(1e9 - fees, rel=1e-9, abs=1e-3)
