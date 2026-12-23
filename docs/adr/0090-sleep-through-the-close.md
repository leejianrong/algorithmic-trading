# ADR-0090: a live session can sleep through the close instead of polling a shut venue

- **Status:** accepted (opt-in)
- **Date:** 2026-12-21
- **Context ADRs:** 0014, 0022, 0042, 0049, 0057

## Context

A live equity session polled a shut venue every interval and ended on the silence
tolerance (ADR-0049: 60 minutes of quiet). That is right for a supervised day run and
wrong for an always-on host: the session dies each evening, and polling a closed book
wastes API quota and fills the log (ALG-52). The calendar seam ADR-0022 anticipated
did not exist.

## Decision

- `PaperSession(next_open=...)`: a callable that returns `None` while the venue is open
  and the next opening time while it is shut. `Engine` and the session stay
  broker-agnostic; they only see this callable.
- Behaviour: after a quiet poll, if the callable reports shut for the **second
  consecutive** quiet poll, sleep until that opening time and reset the silence count.
  One shut poll is not enough: the closing bar completes at the close and a poll just
  before the provider publishes it is quiet too; sleeping on it would trade that bar a day
  stale. An open venue with no bars is still a data outage and still ends the session on
  the silence tolerance. A failing clock lookup falls back to plain polling.
- `RealAlpacaClient.next_open_if_shut()` reads Alpaca's own clock (holidays, early
  closes). It is `None` for crypto, which never closes.
- CLI: `trading paper --live --broker alpaca --sleep-through-close`. **Off by default**:
  every existing launch and the Monday runbook still end on silence. It is an error
  without `--live` and the Alpaca broker.

## Consequences

- Backtest and `--once` paths are untouched (the hook is `None`).
- The clock read is a network call per quiet poll; it only happens on quiet polls.
- Supervised restart (ALG-51) is still needed for crashes; this removes the need for a
  nightly restart, not for supervision.
- Not exercised against the real venue yet: the SDK read is `pragma: no cover` and the
  session logic is covered with fakes. First real use should be a supervised overnight
  session (ALG-53).

## Amendment (2026-12-23, ALG-112): bars that completed while shut are history

The first real wake (equity, 2026-12-21) replayed the 13:00-14:25 UTC pre-open bars as live and
sent their decisions in at the 14:30:14 open: five fills, about $101k, averaging 60 bps adverse.
After a sleep, any bar stamped before the open is now primed as history (ADR-0042), with no
strategy call and no order; trading starts with the first bar at or after the open. A venue that
never sleeps (crypto) never sets the cutoff, so its output is unchanged.
