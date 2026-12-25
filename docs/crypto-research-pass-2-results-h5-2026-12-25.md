# Crypto research pass 2 — H5 result and pass verdict (2026-12-25)

Frozen in [addendum 1](crypto-research-pass-2-addendum-2026-12-24.md) (with its dated band
clarification) before any run. `trend_ensemble`, 17 `crypto_wide` coins, 1d, real Alpaca data,
guardrails off, 3 trials (band 0, 0.05, 0.10), anchored 3-fold walk-forward. Output:
`research/crypto-pass2/h5_walkforward.{txt,csv}`. The forward holdout was not looked at.

| fold | OOS window | tuned band | IS Sharpe | OOS Sharpe | 95% CI |
|---|---|---|---|---|---|
| 0 | 2022-06-06..2023-11-07 | 0.10 | -0.16 | -0.00 | [-1.39, +1.32] |
| 1 | 2023-11-08..2025-04-10 | 0.10 | -0.22 | +0.51 | [-1.85, +2.14] |
| 2 | 2025-04-11..2026-09-12 | 0.10 | +0.25 | -0.61 | [-2.45, +0.68] |

Mean OOS Sharpe **-0.04** (bar 0.3), 1 of 3 folds profitable, deflated skill **0.05** over 143 logged
trials (bar 0.95). **Verdict: killed.**

Pooled span 2022-06-06..2026-09-12, band 0.05, same costs, guardrails off, for context:

| | total return | Sharpe | max drawdown | average exposure | turnover |
|---|---|---|---|---|---|
| equal-weight buy-and-hold, 17 coins | -9.75% | 0.30 | 75% | 100% | 20% |
| H5 | +19.67% | 0.30 | 58% | 37% | 1695% |

H5 beat the equal-weight basket on return (the alt coins fell hard), but with the same Sharpe, a
58% drawdown (the pass's cap is 35%), and it sat 63% in cash; it was not compared favourably with
BTC alone (+149% for BTC+ETH over the span in the H1 note). It fails the scope's H0 and drawdown
criteria on top of the walk-forward kill.

## Pass 2 verdict

| Hypothesis | Result |
|---|---|
| H1 single-SMA trend, BTC+ETH | killed (mean OOS Sharpe -0.12) |
| H2 cross-sectional momentum, 17 coins | killed (-0.06) |
| H3 cost feasibility | intraday closed: about 76 bps per round trip measured |
| H4 same setting on every coin | not run, redundant after H1 |
| H5 three-window trend vote, 17 coins | killed (-0.04, drawdown 58%) |

**No edge found; hold the benchmark.** Nothing survived to the forward holdout or to paper trading.
Distinct trials used: 12 of 30. Caveats stated in the scope apply: about one crypto cycle, survivor
coins, and daily bars only.

A pre-registered fixed 50-day BTC+ETH filter is still the one untested lead (pooled +224% vs +149%
with 35% vs 60% drawdown). It was seen after the fact, so testing it needs a new frozen hypothesis
and fresh data (the holdout); that is the owner's call, not an automatic next step.
