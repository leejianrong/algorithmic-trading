# ADR-0087: a full exit sells exactly what is held

- **Status:** accepted
- **Date:** 2026-12-12
- **Context ADRs:** 0011, 0041, 0058 (section 8)

## Context

`sizing.SHARE_PRECISION = 6` is a US-equity fractional-share convention. Crypto holdings
carry up to 9 decimals, so a target-weight exit rounded *up* past the holding (ADR-0058's
example: held 13.33898895, asked for 13.338989). The live `AlpacaBroker` trims that dust
(ADR-0058 section 8), but `SimulatedBroker` refuses an oversell, so in a **backtest** a
long-or-cash strategy's only exit (ADR-0011) was blocked about half the time on some
assets. A blocked exit reads as "the strategy stayed long", corrupting exactly the
transition-driven signals the crypto research pass depends on. Separately, a sub-`1e-6`
residue was dropped as dust, so the position could never leave.

## Decision

In `sizing._size_one`, a target weight of 0 on a held position emits a SELL of exactly
`current`, bypassing the rounding. A tolerance of `1e-12` keeps float noise on an equity
holding (e.g. `0.1 + 0.2`) on the old rounding path, so equity output is byte-identical:
a four-strategy synthetic backtest hashed identical (`equity_curve.csv`, `result.json`)
before and after. Partial rebalances still round to `SHARE_PRECISION`; the broker-side
trim stays as defence in depth.

## Consequences

- Crypto backtests can always fully exit. Published crypto figures that depended on a
  blocked exit may move; none of them is a recorded result of record.
- Not changed: rounding of partial sells and of buys, which could still leave a
  sub-dust residue after a *partial* exit. Inert, named in ADR-0058.
