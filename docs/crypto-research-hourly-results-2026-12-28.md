# Crypto hourly trend check: results (2026-12-28)

Run exactly as frozen in [the pre-registration](crypto-research-hourly-check-2026-12-28.md)
(ALG-130): data gate, then 3 trials, pass-3 verdict rules, judged at 76 bps. Raw output and the
summary table are in `research/crypto-hourly/`; the harness is `scripts/hourly_run.py`. The holdout
was not looked at, because no row survived. The ledger now counts 233 trials.

**Data gate:** passed. BTC and ETH hourly tapes are 100% dense over the OOS span (37,413 and 37,411
of 37,416 bars). Neither coin was dropped.

## Verdicts: all three killed

Pooled OOS 2022-06-06..2026-09-12, BTC+ETH, return after costs. H0 (buy-and-hold) is +95%.

| Row | Window | OOS Sharpe (3 folds) | 40 bps (maker case) | 60 bps shipped | 76 bps judged | 120 bps | Max DD at 76 | Verdict |
|---|---|---|---|---|---|---|---|---|
| X1 | 120 bars (5 d) | -2.54 (-2.22, -2.30, -3.09) | -89% | -98% | -99% | -100% | 99.5% | killed |
| X2 | 480 bars (20 d) | -0.18 (-0.20, +0.06, -0.39) | +23% | -31% | -56% | -87% | 70% | killed |
| X3 | 1200 bars (50 d) | +0.10 (+0.21, -0.06, +0.14) | +57% | +8% | -14% | -54% | 53% | killed |

- **X1 and X2** are killed on mean OOS Sharpe at or below zero. X1's bootstrap interval is entirely
  below zero in all three folds: the rule loses money, not merely fails to win.
- **X3** has a small positive Sharpe but is killed on the second rule: pooled return of -14% at
  76 bps against H0's +95%. It also fails the sign rule at 120 bps.
- **Even the illustrative maker case does not rescue it.** At 40 bps the best row (X3, +57%) is
  still below buy-and-hold (+95%), so no row would have survived even with maker execution.
- Same idea on daily bars, same dates (pass 3 cost table): +206% at 76 bps. Hourly gives up
  all of that and more. The trades pile up: costs rise faster than the signal improves.

## Reading

H3's reasoning holds up under a backtest, not just arithmetic. Measured at 76 bps, hourly trend
rules do not cover their own costs, and the shorter the window the worse the result. The only
version that looks alive on a daily basis, the 50-day filter, gets worse when sampled hourly,
which is cost and noise, not a different market.

No hourly row is a candidate for the forward run. The result does not test hourly strategies
unrelated to trend, other windows, or execution with real limit orders; those remain untested, not
disproven. Caveats from pass 3 stand: about one cycle, two coins, survivors, and no span of this
data unseen.
