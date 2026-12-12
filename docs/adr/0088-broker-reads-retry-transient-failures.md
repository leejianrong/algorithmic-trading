# ADR-0088: broker reads retry a transient transport failure; submits never do

- **Status:** accepted
- **Date:** 2026-12-12
- **Context ADRs:** 0020, 0033, 0035, 0041, 0043

## Context

A single `ConnectionResetError` during `AlpacaBroker._reconcile` -> `get_account`
(observed live 2026-09-13) propagated through `Engine._step` and ended the whole paper
session, while the same poll's data fetch survived the same blip (ADR-0035). The
"runs unattended" goal needs both sides to survive a transient network error.

## Decision

`AlpacaBroker` wraps its idempotent reads (`get_account`, `list_positions`, `get_order`)
in `_read`: on an `OSError` (which covers `ConnectionResetError`, `TimeoutError` and the
`requests` connection/timeout errors the SDK passes through) it waits 1s, 2s, 4s on the
injected clock and retries, then lets the original error propagate. A credential,
rate-limit or API error is not an `OSError` and propagates at once.

**`submit_order` is deliberately not retried.** A reset there may mean the order was
placed; resending could double the position. It still propagates as "we could not ask"
(ADR-0041). Making that safe would need an idempotency key (`client_order_id`) or an
open-orders lookup, which is a separate decision.

## Consequences

- A blip of a few seconds no longer ends a session; an outage past ~7s still does, loudly.
- A transient submit failure can still end a session. That is the remaining gap.
- The retry waits happen on the session clock; tests use `FakeClock` and never sleep.
