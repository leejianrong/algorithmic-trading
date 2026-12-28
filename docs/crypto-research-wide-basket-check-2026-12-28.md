# Crypto wide-basket check of the 50-day filter: pre-registration (2026-12-28)

> **Status: frozen when this PR merges. Nothing here has been run.** Anything changed after that
> goes in a dated addendum. Follows [pass 3](crypto-research-pass-3-results-2026-12-27.md), which
> tested the 50-day filter (F0) on BTC+ETH only and left it **inconclusive**. Pass 3's scope said
> the wide basket would be run only for survivors; nothing survived, so this is a new, separately
> registered check, not a reading of that rule.

## Question

Does the plain 50-day filter (long a coin while its close is above its 50-day SMA, else cash)
add anything on coins other than BTC and ETH, or is the BTC+ETH result a feature of those two
coins? One idea, one parameter setting, no tuning.

## Universe (fixed by a mechanical rule, before any return was looked at)

Start from `crypto_wide` (17 USD pairs, [rule](../src/trading/universe.py)). Keep a coin iff
Alpaca's first daily bar is **on or before 2021-12-02**, so it has at least six months of history
before the first out-of-sample window opens (2022-06-06). That leaves **13 coins**: BTC, ETH, LINK,
LTC, BCH, DOGE, UNI, BAT, AAVE, GRT, SUSHI, AVAX, YFI. **Dropped for short history:** SHIB
(2023-03), CRV, DOT, XTZ (2023-08). Coins that join mid-sample trade only from their first bar;
an equal split is taken over the coins quoted that bar, as the strategy already does.

## Trials (2 new, both recorded in the shared ledger)

| ID | Strategy | Coins | Role |
|---|---|---|---|
| W1 | `sma_crossover` fast=1, slow=50 | all 13 | **primary**, judged |
| W2 | same | the 11 coins other than BTC and ETH | generalisation check, judged on the same rules |

**Cap: 2 trials**, plus 1 reserved for a rerun after a bug. The ledger already holds about 170
trials, so the deflation bar (>= 0.95) is close to out of reach for either row; that is accepted
and stated up front. Per-coin runs (13) are **descriptive only**: reported, never used for a
verdict, never tuned, not counted as trials because no coin is selected from them.

## Data, windows, costs (as pass 3)

Real Alpaca 1d bars to 2026-09-12; anchored 3-fold walk-forward, OOS windows 2022-06-06..2023-11-07,
2023-11-08..2025-04-10, 2025-04-11..2026-09-12. Guardrails off, `--max-position 0.5` (not binding
with 11 to 13 slots). Shipped crypto cost model (25 bps fee + 5 bps slippage a side), then
re-run at **40, 76 and 120 bps** round trip. **Added stress: 200 bps**, reported only, because
small coins cost more than BTC and ETH and that cost is unmeasured here.

**H0:** equal-weight buy-and-hold of the same coins on the same days, using the cost-aware
`buy_and_hold_for` (ALG-127).

**Disclosure:** the BTC+ETH lead was seen over these same dates. No 50-day result has been
looked at on any other coin. The coin list was informed by pass-2 H2, which ran on the same pool,
so these tapes have been seen for a different strategy. Survivorship is the same two-layer bias as
`crypto_wide` (hindsight picks, venue as survivor filter): every result is an upper bound.
The only clean data is the **forward holdout from 2026-09-13**, looked at **once**, and only for a
row that survives.

## Verdicts (identical to pass 3, decided before any run)

- **Killed:** mean OOS Sharpe <= 0, **or** pooled OOS return below H0, **or** the sign of excess
  return flips at 120 bps.
- **Survives:** mean OOS Sharpe >= 0.3, retention >= 50%, pooled OOS max drawdown <= 35%,
  bootstrap interval on excess return over H0 excludes zero, deflated skill >= 0.95 over the whole
  ledger, and positive at 120 bps.
- **Inconclusive:** anything else. No tuning follows. The next step would be adding that
  basket to the forward paper run, not a new variant.
- Beating H0 on drawdown only is reported as risk reduction, not edge.

## How to read the result

- W1 and W2 both fail: the filter does not generalise, and BTC+ETH is the only place it has looked
  good. The forward run on BTC+ETH keeps going unchanged.
- W2 passes where W1 does not (or the reverse): reported as it is, with the per-coin table, and not
  acted on without a further pre-registration.
- A positive result changes nothing about the forward run on its own. It would justify one more
  pre-registered step, never a launch.

Run with the pass-3 harness builders; the script refuses any trial count other than the 2 above.
