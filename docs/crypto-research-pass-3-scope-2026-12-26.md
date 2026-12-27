# Crypto research pass 3 — scope: indicators, breakouts and exits (2026-12-26)

> **Status: frozen when this PR merges. Nothing in pass 3 has been run.** Anything changed after
> that goes in a dated addendum. Follows [pass 2](crypto-research-pass-2-results-h5-2026-12-25.md)
> (no edge found, hold the benchmark) and the
> [literature survey](crypto-strategy-literature-survey-2026-12-24.md).

## Why

Backtests cost seconds; false discoveries cost money. Every variant tried raises the chance one
looks good by luck, so the **number of trials is the budget**, not the compute. This pass tests a
wide but fixed family of standard technical tools, with the cap, the correction and the verdict
rules set now.

Pass 2 also killed three ideas on samples too small to separate skill from noise. Pass 3 therefore
has a third outcome, **inconclusive**, so a promising result that cannot be proven is not
reported as dead.

## Data, windows, costs

- Real Alpaca data, 1d bars, 2021-01-01..2026-09-12; **BTC/USD + ETH/USD first**. The wide basket
  (`crypto_wide`) is re-run **only** for survivors.
- Anchored 3-fold walk-forward as in pass 2 (OOS: 2022-06-06..2023-11-07, 2023-11-08..2025-04-10,
  2025-04-11..2026-09-12). Strategies with no free parameter are simply scored on the same OOS
  folds.
- Guardrails off for every row compared (the 20% halt cripples buy-and-hold), shipped crypto cost
  model, then survivors re-run at **40, 76 and 120 bps** round trip.
- **Disclosure:** the fixed 50-day lead was seen on BTC+ETH over 2022-06..2026-09, which these
  folds cover. No span of this data is unseen. The only clean data is the **forward holdout from
  2026-09-13**, about 3.5 months, looked at **once**, for survivors only. At that length it can
  catch a collapse, not prove an edge.
- Benchmarks (H0): BTC+ETH buy-and-hold on the same basis, and for the wide basket equal-weight
  buy-and-hold.

## The family (fixed grids; BTC+ETH, long-or-cash)

| ID | Mechanism | Grid | Trials |
|---|---|---|---|
| F0 | Price above its 50-day SMA (the pass-2 lead), no tuning | fixed | 1 |
| F1 | EMA crossover | (fast, slow) in (10,50), (20,100), (50,200) | 3 |
| F2 | MACD signal-line cross | (12,26,9), (24,52,18) | 2 |
| F3 | Donchian breakout: enter on N-day high, exit on N/2-day low | N in 20, 50, 100 | 3 |
| F4 | F0 gated by ADX(14) above a threshold | 20, 25 | 2 |
| F5 | Bollinger reversion (20 days), with and without the weekly-trend gate | k in 2.0, 2.5; gate off/on | 4 |
| F6 | Stochastic (14,3) 20/80 reversion, with and without the weekly-trend gate | gate off/on | 2 |
| F7 | Candlesticks: doji, engulfing, hammer (exploratory) | one strategy each | 3 |
| F8 | Exit overlays on F0: ATR(14) stop at 2x or 3x, 3x trailing, time exit after 20 or 40 bars | as listed | 5 |

BTC+ETH total **25 trials**. Survivors on the wide basket: up to 25 more. **Hard cap 60 new
trials for the pass**, reserve 10 for reruns after a bug. Every trial goes to the shared ledger
(`research/crypto_research_ledger.jsonl`); the deflation counts everything in it. Going over the cap
needs a dated addendum and the report must say the pass overran. RSI mean reversion was killed in
pass 1 and is not re-run.

**Excluded, with reasons:** chart patterns (triangles, flags, head and shoulders, hand-drawn
trendlines and support lines) need a person or a fuzzy matcher to decide what counts, so any result
would depend on that choice; a mechanical Donchian channel (F3) is the testable version. Short,
perpetual and funding-rate trades are out of scope (long-only spot).

## Verdicts, per strategy (decided by these numbers, before any run)

- **Killed:** mean OOS Sharpe <= 0, **or** pooled OOS raw return below H0, **or** the sign of
  excess return flips at 120 bps.
- **Survives:** mean OOS Sharpe >= 0.3, IS-to-OOS retention >= 50%, pooled OOS max drawdown
  <= 35%, bootstrap interval on excess return over H0 excludes zero, deflated skill >= 0.95 over
  the whole ledger, and positive at 120 bps.
- **Inconclusive:** anything else. Next step is **not** more tuning: a small forward paper run on
  the supervised crypto session (daily bars, $500-$1,000 scale), cost-capped, judged against the same
  benchmark after a pre-committed duration.
- A strategy that beats H0 on **drawdown only** is reported as risk reduction, not edge.

## After the run

Survivors: holdout once, wide basket, then supervised paper. Nothing here changes pass 2's verdict.
Caveats stated in pass 2 apply: about one crypto cycle, survivor coins, daily bars only.

## Clarification (2026-12-27, before any pass-3 run)

- **Which member is judged.** For a grid, the "pooled OOS raw return vs H0" and drawdown rules are
  applied to the member the walk-forward tuner chose in the **last** fold (the one that would be
  deployed). Every member's pooled numbers are still reported, and every member counts as a trial.
- **Grids that are not a cross product** (F1 and F2 pairs, F7's three patterns, F8's three exit
  types) run as separate sweeps, one member each, in `scripts/pass3_run.py`; trials are unchanged
  (25). The script refuses to run if its planned count differs from this table.
- `gate` is a 0/1 parameter. Sweeps and pooled backtests use `--no-guardrails --max-position 0.5`.
