# ADR-0089: the sizer sizes against held plus in-flight quantity

- **Status:** accepted
- **Date:** 2026-12-14
- **Context ADRs:** 0002, 0007, 0036, 0087

## Context

`sizing.size` computed `target - held`. While an order was parked at the venue the
portfolio read flat, so the same order was regenerated every bar. ADR-0036 added a
broker-side refusal of the duplicate (option B); this is the intent-level fix (option
A, ALG-43), so no duplicate is created and any slow-fill venue is covered.

## Decision

- `Broker.in_flight(symbol) -> float` is on the protocol: signed quantity submitted and
  unsettled (buys positive). `SimulatedBroker` sums its queue, `AlpacaBroker` its pending
  orders' requested quantities, `ShadowBroker` delegates.
- `size(..., in_flight=None)` sizes a target against `held + in_flight`. `Engine` passes
  `broker.in_flight`.
- A sell is capped at what is actually held: a pending buy is not shares yet, so a target
  of zero with a buy parked sells nothing this bar (the next bar exits it once filled).
- ADR-0036's refusal stays as defence in depth; it is simply no longer reached by a
  sized target.

## Consequences

- Backtest output is byte-identical: `SimulatedBroker` fills its whole queue before the
  strategy runs, so `in_flight` is zero at every decision point except a symbol with no
  bar that timestamp, which this changes on purpose. Verified by hashing equity CSVs and
  result.json for three strategies before and after.
- The end-to-end parked-order test now asserts zero rejections instead of `BARS - 1`
  suppressed duplicates.
- Partial fills are netted at the requested quantity, not the unfilled remainder; the
  difference is corrected on the next bar once the order settles.
