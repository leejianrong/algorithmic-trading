# ADR-0091: a supervised restart adopts the orders the venue is still working

- **Status:** accepted
- **Date:** 2026-12-21
- **Context ADRs:** 0033, 0036, 0043, 0048, 0049, 0089, 0090

## Context

An always-on host wants a crashed session back (ALG-51). Two things made that unsafe:
`AlpacaBroker._pending` is process-local, so a restarted session cannot see the order its
predecessor left working (crypto orders are GTC and never expire), and the duplicate guard
(ADR-0036) and the sizer's in-flight netting (ADR-0089) both read that set. A restart would
send the order again. Separately, a supervisor that restarts on *any* exit would spin on a
session that finished on purpose.

## Decision

- `AlpacaClient.list_open_orders()` returns the venue's working orders for the client's own
  asset class. `AlpacaBroker.__init__` adopts each into the pending set at its **unfilled**
  quantity, after the first reconcile, and logs a warning per order. Adopted orders settle
  through `on_bar` like any other; the divergence shadow never saw them, so their fills land
  on its `unmatched_live_fills` list rather than on a row.
- The supervisor is a systemd user unit, not Docker: the host is a plain PC, Dopbase and uv
  already run natively, and `dopbase run` execs so signals pass straight through.
  `Restart=on-failure` with `RestartPreventExitStatus=2`, `RestartSec=60` and
  `StartLimitBurst=3` per hour. Exit 0 (SIGTERM, silence, bar limit) is never restarted.
- `paper_session.sh run` gives every start a fresh `--out`, and `launch`/`run` refuse to start
  when a live session for the same market is already running.

## Consequences

- A crash during a poll costs at most one restart's warmup, and no duplicate order.
- The drawdown halt latch is **not** carried across a restart (peak equity resets); a crash
  after a halt trades again. Persisting it is a separate decision.
- A silence stop leaves the unit down on purpose; an operator restarts it.
- A transient `submit_order` failure still ends the session, but it is now a restart
  rather than a dead night, and adoption covers the case where the order was in fact placed.
