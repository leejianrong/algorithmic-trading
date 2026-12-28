# Crypto hourly trend check: pre-registration (2026-12-28)

> **Status: DRAFT for Jian's review. Not frozen until this PR merges. Nothing here has been run.**
> Anything changed after merge goes in a dated addendum. Follows
> [pass 2 H3](crypto-research-pass-2-results-h1-h3-2026-12-24.md), which closed 5m to 1h **on a cost
> estimate**, not on a backtest. This tests that estimate.

## Question

H3 reasoned that anything from 5m to 1h cannot cover about 76 bps per round trip (bps = basis
points, 1/100 of a percent; 76 bps = 0.76%). That figure came from one 35-fill session at 5m. Does a
plain **hourly** trend filter, the same idea as the 50-day filter on faster bars, beat buy-and-hold
**after** realistic costs, on BTC and ETH? One idea, three fixed windows, no tuning.

## Family (BTC/USD + ETH/USD, 1h bars, long-or-cash)

Price above its N-bar SMA is long, otherwise cash (`sma_crossover`, fast=1, slow=N), one latch per
coin, 0.95 split across the coins quoted.

| ID | Window N (bars) | Equals | Trials |
|---|---|---|---|
| X1 | 120 | 5 days | 1 |
| X2 | 480 | 20 days | 1 |
| X3 | 1200 | 50 days (same lookback as the forward run) | 1 |

**Cap: 3 trials**, 1 reserved for a rerun after a bug. Each goes to the shared ledger; the
deflation counts everything in it (221 trials now), so a deflated skill of 0.95 is close to out of
reach and is accepted up front. No other timeframe, window or coin is tried in this check.

## Data, windows, costs

- Real Alpaca 1h bars, 2021-01-01..2026-09-12, **if** the venue serves them densely. A
  **data gate runs first**: any coin whose hourly tape is under 95% dense over the OOS span is
  reported and dropped before any strategy is run, and the check says so. If neither coin passes, the
  check ends as "no data".
- Same anchored 3-fold walk-forward and OOS windows as pass 3 (2022-06-06..2023-11-07,
  2023-11-08..2025-04-10, 2025-04-11..2026-09-12). Guardrails off, `--max-position 0.5`.
- **Cost scenarios (round trip), all reported for every row:**
  - **60 bps**: the shipped model (25 bps fee + 5 bps slippage, a side).
  - **76 bps**: the measured 5m cost. **Judged scenario** (the realistic one).
  - **120 bps**: stress.
  - **40 bps**: "maker case" (15 bps fee + 5 bps slippage a side). **Illustrative only.** The engine
    sends market orders and cannot be a maker (`config.py`); a limit-order fill model, fill rate and
    adverse selection are not built or measured. A row that works only here is **not** a survivor.
- **Turnover is reported for every row**: round trips per year and the annual cost drag, so a
  reader can see cost without rerunning.
- **H0:** BTC+ETH buy-and-hold on the same days (cost-aware, ALG-127). **Reference:** the daily
  50-day filter's pooled OOS result from pass 3 on the same dates, so hourly is compared with the
  thing already running.

**Disclosure:** the 50-day lead on daily bars was seen on these dates. No hourly trend result has
been looked at. The measured 76 bps comes from a different bar size and one session; hourly slippage
could be lower or higher, which is why 60 and 120 bps are reported too. The only clean data is the
**forward holdout from 2026-09-13**, looked at once, for a survivor only.

## Verdicts (the pass-3 rules, decided before any run; cost scenario judged = 76 bps)

- **Killed:** mean OOS Sharpe <= 0, **or** pooled OOS return below H0, **or** the sign of excess
  return over H0 flips at 120 bps.
- **Survives:** mean OOS Sharpe >= 0.3, retention >= 50%, pooled OOS max drawdown <= 35%, bootstrap
  interval on excess return over H0 excludes zero, deflated skill >= 0.95, positive at 120 bps. A
  survivor must **also** beat the daily 50-day reference on pooled OOS return at 76 bps, or hourly
  adds nothing.
- **Inconclusive:** anything else. The next step is not more windows. It is a cost measurement:
  an hourly slice on the forward paper session or a maker-fill test, pre-registered separately.
- Beating H0 on drawdown only is risk reduction, not edge.

## How to read the result

- All three killed: hourly is closed on measured cost, H3's estimate stands on a backtest, and the
  answer to "why not hourly" becomes a number instead of a paragraph.
- A row alive only at 40 bps: reported as a cost-execution question for a later, separate step.
- A positive result changes nothing about the running forward test; it earns one more
  pre-registered step, never a launch.

Run with the pass-3 harness builders; the script refuses any trial count other than 3.
