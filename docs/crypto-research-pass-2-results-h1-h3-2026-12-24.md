# Crypto research pass 2 — H1 and H3 results (2026-12-24)

Scope: [`crypto-research-pass-2-scope-2026-12-09.md`](crypto-research-pass-2-scope-2026-12-09.md), frozen.
H4 has **not** been run; H2 is appended at the end. Real Alpaca data, 1d bars,
BTC/USD + ETH/USD, shipped crypto cost model, 2021-01-01..2026-09-12. The forward holdout
(2026-09-13 onward) was **not** looked at: H1 is not a survivor.

## H1 — price above one long SMA, else cash

Implemented as `sma_crossover --param fast=1 --param slow={50,100,200}` (a 1-bar average is the
close). Command: `trading sweep ... --folds 3 --wf-mode anchored --bootstrap`, output in
`research/crypto-pass2/h1_walkforward.{txt,csv}`.

| fold | OOS window | tuned slow | IS Sharpe | OOS Sharpe | 95% CI |
|---|---|---|---|---|---|
| 0 | 2022-06-06..2023-11-07 | 50 | +0.12 | +0.56 | [-0.83, +2.02] |
| 1 | 2023-11-08..2025-04-10 | 200 | +0.42 | -0.43 | [-2.17, +1.17] |
| 2 | 2025-04-11..2026-09-12 | 200 | +0.58 | -0.50 | [-3.19, +1.17] |

Mean OOS Sharpe **-0.12** (kill bar 0.3); IS-to-OOS retention **-32%** (bar 50%); 1 of 3 folds
profitable; deflated probability of skill 0.40 after 116 logged trials (bar 0.95). Every interval
straddles zero.

**Verdict: killed** on the frozen criteria (mean OOS Sharpe, retention, deflation).

Not part of the verdict, recorded so it is not rediscovered as a finding. A fixed-parameter backtest
over the combined OOS span 2022-06-06..2026-09-12, guardrails off, same cost model:

| | total return | Sharpe | max drawdown | entries |
|---|---|---|---|---|
| buy-and-hold BTC+ETH | +149% | 0.66 | 60% | 2 |
| slow=50 | +224% | 0.98 | 35% | 77 |
| slow=100 | +152% | 0.84 | 39% | 53 |
| slow=200 | +87% | 0.67 | 34% | 27 |

With the default 20% drawdown halt on, buy-and-hold is crippled (six halts, 59% average exposure,
+45%), so the guardrail-off row is the fair comparison. slow=50 beat buy-and-hold on raw return with
a drawdown at the 35% cap, but this is one fixed window picked after the walk-forward, over two
correlated assets and 77 entries. That is a lead for a **new pre-registered** hypothesis, not a
result, and the walk-forward shows why: the tuner chose slow=200 in the two later folds and lost.

## H3 — cost feasibility for anything faster than daily

Measured on the live 5-minute crypto session of 2026-12-21 (35 fills, about $34k traded):
taker fee 25 bps per side (taken in quantity, so invisible to the divergence report) plus mean
slippage 13.1 bps (the model assumed 5). That is about **38 bps per side, 76 bps per round trip**,
against about 54 assumed in the scope.

A strategy must earn more than that gross, per round trip, before it earns anything. At the live
session's 1.4x daily turnover on equity the drag is roughly 1.4 x 38 bps = 53 bps a day, over 190% a
year. No documented intraday crypto signal in this bench's reach is near that. **Anything at 5m to
1h is closed on cost**; the same arithmetic at 1d with the 53-77 round trips of slow=50 over 4.3
years costs about 3% a year, which is why daily is the only frequency still open.

## Budget and next

Ledger: this run added 9 logged trials (3 parameter sets x 3 folds), 107 carried. The scope's cap of
30 new trials is a count of distinct trials, 3 allocated to H1: used 3 of 30 by that count.
H2 (cross-sectional monthly on `crypto_wide`, 8 trials) and H4 (same H1 setting on all coins, 10)
remain. Note: H4 is now of limited value, since the H1 parameters it would apply are the ones just
killed.

## H2 — cross-sectional momentum on `crypto_wide` (added 2026-12-24, same day)

`cross_sectional`, long-only, monthly rebalance, 17 coins, `--max-position 0.35`, grid
lookback {30, 60, 90} x top_k {3, 5} (6 trials), anchored 3-fold walk-forward. Output in
`research/crypto-pass2/h2_walkforward.{txt,csv}`.

| fold | OOS window | tuned | IS Sharpe | OOS Sharpe | 95% CI |
|---|---|---|---|---|---|
| 0 | 2022-06-06..2023-11-07 | lookback 30, top 3 | +0.97 | +0.43 | [-1.42, +1.85] |
| 1 | 2023-11-08..2025-04-10 | lookback 30, top 3 | +0.87 | -0.05 | [-1.33, +1.31] |
| 2 | 2025-04-11..2026-09-12 | lookback 30, top 3 | +0.73 | -0.55 | [-1.86, +0.81] |

Mean OOS Sharpe **-0.06**, retention -6%, 1 of 3 folds profitable, deflated skill 0.47 over 134
logged trials. **Verdict: killed.** Every interval straddles zero. Budget: 9 of 30 distinct trials
used (H1 3, H2 6). H4 is not being run (see above). Addendum for the next hypothesis:
[`crypto-research-pass-2-addendum-2026-12-24.md`](crypto-research-pass-2-addendum-2026-12-24.md).
