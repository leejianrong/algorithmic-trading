# ADR-0092 — Stops, targets and time exits are a strategy overlay, not an engine feature

**Status:** accepted (2026-12-27, ALG-122)

## Context
A position only closed when its strategy's own signal flipped. Crypto pass 3 needs ATR stops and
targets, a trailing stop and a time exit, and a small live account needs stops most of all. The
engine is the one place that trades (ADR-0002) and equity output must stay byte-identical (CLAUDE.md).

## Decision
`ExitOverlay` (`strategies/exit_overlay.py`) wraps any strategy. On each completed bar it checks every
open position and turns a hit into an ordinary `TargetWeight(symbol, 0.0)`, which the sizer, guardrails
and broker handle like any intent and which fills on the next bar (ADR-0001). No engine, broker or
sizer code changes.

* Stop and target are measured from the portfolio's average price using the ATR(14) seen when the
  overlay first sees the position; the trailing stop uses the current ATR; the time exit counts bars.
* After an exit the symbol stays flat until the wrapped strategy itself next targets zero, so a
  stateless signal cannot re-buy on the next bar.
* Daily bars only reveal the close: a stop fills one bar after it is crossed, at that bar's open.
  Intrabar stop fills are not modelled, and the docs must say stop prices are not guaranteed.

## Consequences
Existing strategies are untouched (byte-identical by construction). Live and backtest share the path.
State (entry ATR, bars held) lives in the overlay and restarts from the first bar it sees a position,
so a restarted session measures time-in-trade from the restart.
