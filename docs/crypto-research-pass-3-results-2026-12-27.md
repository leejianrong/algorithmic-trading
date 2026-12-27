# Crypto research pass 3 — results (2026-12-27)

Run exactly as frozen in [the scope](crypto-research-pass-3-scope-2026-12-26.md) by
`scripts/pass3_run.py`: 25 trials, BTC+ETH, 1d, real Alpaca data, guardrails off, anchored 3-fold
walk-forward, shared ledger (deflation counts everything in it). Raw outputs and the generated
table are in `research/crypto-pass3/` (`summary.md`, one `*_walkforward.txt` per run,
`cost_sensitivity.txt`). The forward holdout was **not** looked at: nothing survived.

## Verdicts

Rules (frozen): **killed** if mean OOS Sharpe <= 0, or the pooled OOS return of the member the
tuner chose in the last fold is below H0, or the excess flips sign at 120 bps; **survives** only if
every survival bar is met, including deflated skill >= 0.95 over the whole ledger; otherwise
**inconclusive**. H0 as run by the harness: engine buy-and-hold BTC+ETH, pooled 2022-06-06..2026-09-12,
**+149.5%**, max drawdown 60%.

| Run | Mean OOS Sharpe | Pooled return, chosen member | Drawdown | Deflated skill | Verdict |
|---|---|---|---|---|---|
| F0 price > SMA50 (the lead) | +0.70 | +224% | 34.7% | 0.04 | **inconclusive** |
| F1a EMA 10/50 | +0.42 | +79% | 41.9% | 0.52 | killed (below H0) |
| F1b EMA 20/100 | +0.09 | +68% | 25.4% | 0.30 | killed (below H0) |
| F1c EMA 50/200 | -0.23 | +138% | 23.1% | 0.75 | killed (Sharpe <= 0) |
| F2a MACD 12/26/9 | +0.17 | +52% | 42.7% | 0.65 | killed (below H0) |
| F2b MACD 24/52/18 | +0.48 | +119% | 38.2% | 0.73 | killed (below H0)* |
| F3 Donchian (n=20 chosen) | +0.07 | +10% | 47.9% | 0.07 | killed (below H0) |
| F4 ADX-gated SMA50 (threshold 25) | +0.43 | +125% | 22.7% | 0.01 | killed (below H0)* |
| F5 Bollinger reversion (k 2.5, gated) | +0.38 | +30% | 13.6% | 0.76 | killed (below H0) |
| F6 stochastic reversion (ungated) | +0.73 | +116% | 47.8% | 0.05 | killed (below H0)* |
| F7a doji | +0.24 | +18% | 30.0% | 0.60 | killed (below H0) |
| F7b engulfing | -0.04 | -6% | 27.9% | 0.02 | killed (Sharpe <= 0) |
| F7c hammer | +0.32 | +13% | 22.5% | 0.02 | killed (below H0) |
| F8a SMA50 + 2x ATR stop | +0.71 | +229% | 33.6% | 0.35 | **inconclusive** |
| F8b SMA50 + 3x trailing stop | +0.76 | +227% | 31.0% | 0.01 | **inconclusive** |
| F8c SMA50 + 40-bar time exit (chosen) | +0.85 | +207% | 34.7% | 0.72 | **inconclusive** |

**Nothing survives**: no deflated skill reaches 0.95, and they cannot, since the ledger now holds
about 170 trials.

## Two things that change how to read the table

1. **The H0 number is unstable.** The engine's `buy_and_hold` retries a rejected entry, and the
   rejections differ by cost level, so the same two-coin buy-and-hold returns +91%, +149% or +126%
   depending on the fee setting (12 and 32 orders were rejected in two of those runs). A clean
   50/50 buy-and-hold computed straight from the bars
   (`research/crypto-pass3/h0_clean_buy_and_hold.py`) returns about **+98%** with a **58%** drawdown,
   almost independent of cost (+97% at 120 bps). Against that benchmark the three rows marked * would
   be **inconclusive**, not killed. No verdict was changed after seeing this; the table follows the
   frozen rule, and the benchmark defect is the thing to fix (below).
2. **The four inconclusive rows are one idea.** F0, F8a, F8b and F8c are all "price above its 50-day
   average, BTC+ETH", with different exits. The exits did not add return (pooled +207% to +229%
   against +224% plain). The trailing stop cut the drawdown from 34.7% to 31.0% and nudged Sharpe
   from 0.98 to 1.05, which is risk reduction at best, and a difference this small is within noise.

## Cost sensitivity (the four inconclusive members; pooled OOS, guardrails off)

| Round trip | F0 plain | + 2x stop | + 3x trail | + 40-bar exit | Engine buy-and-hold | Clean 50/50 hold |
|---|---|---|---|---|---|---|
| 40 bps | +248% | +253% | +249% | +231% | +91% | +98% |
| 76 bps (measured live) | +206% | +212% | +210% | +189% | +126% | +98% |
| 120 bps | +162% | +167% | +168% | +145% | +66% | +97% |

The excess return over buy-and-hold stays positive at 120 bps for all four, so the cost-flip kill
does not fire. At 120 bps the plain filter's drawdown is 36.2%, just over the 35% bar.

## What this does and does not say

- **Not found:** an edge that survives the multiple-testing correction. The best single hypothesis
  is the same lead pass 2 found after the fact; pass 3 did not add independent support, because its
  out-of-sample folds overlap the data the lead was found on (disclosed in the scope).
- **Not established either way:** whether the 50-day filter works. The sample is about one crypto
  cycle on two correlated coins (77 entries), too short to prove it.
- **Everything else is dead or dominated:** reversion, candlesticks, MACD and breakouts all lose to
  buy-and-hold under the frozen rule, and the oscillator/pattern families are the weakest.

## Next, per the scope

An inconclusive result goes to a small forward paper run, not more tuning and not the holdout (the
holdout is for survivors only). Proposed: the plain F0 filter (not the exit variants, which add
nothing) on the supervised crypto session, daily bars, BTC+ETH, judged against buy-and-hold after a
pre-committed duration. Before that: fix the buy-and-hold benchmark (rejected-entry retries), and
ALG-113 (small-account cash rules).

## Addendum (2026-12-27, ALG-127): H0 corrected, three verdicts change

The benchmark defect above is fixed: `buy_and_hold` now sizes its headroom from the venue's per-side
cost (`buy_and_hold_for`, used by the CLI and by `--benchmark`), so it invests on the first fill bar
with no rejected orders. On the same BTC+ETH window, with guardrails off, it now returns
**+90.4%** at the shipped costs (+90.6% at 40 bps round trip, +89.5% at 120 bps): stable across fee
settings, where the old figure moved between +66% and +149%. The earlier "+149%" was an artefact.

Applying the frozen rule unchanged to the corrected H0 (+90.4%), the pooled return of three
strategies that were killed for falling below it now clears it, so they become **inconclusive**:

| Run | Pooled return, chosen member | Max drawdown | Corrected verdict |
|---|---|---|---|
| F2b MACD 24/52/18 | +119% | 38.2% | inconclusive (drawdown above the 35% bar) |
| F4 ADX-gated SMA50, threshold 25 | +125% | 22.7% | inconclusive |
| F6 stochastic reversion, ungated | +116% | 47.8% | inconclusive (drawdown far above the bar) |

Every other verdict stands (F1c and F7b die on Sharpe <= 0; the rest are below even +90%). The
correction favours the strategies, so it is stated here rather than applied quietly. Nothing
survives either way: no deflated skill reaches 0.95.
