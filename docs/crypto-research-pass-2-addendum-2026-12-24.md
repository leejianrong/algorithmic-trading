# Crypto research pass 2 — addendum 1: H5, a trend ensemble (2026-12-24)

> **Status: frozen when this PR merges. Nothing in H5 has been run.** Addendum to the frozen
> [scope](crypto-research-pass-2-scope-2026-12-09.md); the scope is unchanged. Source: the
> [literature survey](crypto-strategy-literature-survey-2026-12-24.md), candidate 1.

## Why

H1 (one SMA, BTC+ETH) and H2 (cross-sectional momentum) were killed
([results](crypto-research-pass-2-results-h1-h3-2026-12-24.md)). H1's walk-forward tuner chose the
200-day window in both later folds and lost; a fixed 50-day window looked good over the pooled
span, but that was seen after the fact. H5 tests the idea that sits behind both without letting a
tuner choose the window: **vote across several windows, on every coin, with nothing tuned per coin**.

**Disclosure.** The H1 lead was seen on 2022-06..2026-09 BTC+ETH data, which H5's walk-forward
windows overlap. H5 therefore cannot call that span clean; the only clean data is the forward
holdout (2026-09-13 onward), looked at once, for a survivor only.

## H5 — definition (mechanism, counterparty)

Long-only spot, 1d bars, `crypto_wide` (17 coins), 2021-01-01..2026-09-12. *Counterparty:* late,
retail-driven trend chasers who sell into declines.

- **Signal per coin:** the fraction of the three windows {50, 100, 200} days in which the close is
  above that window's SMA: 0, 1/3, 2/3 or 1. The window set is **fixed, not tuned**.
- **Target weight per coin:** `signal / N`, where N is the number of coins with a first bar by that
  date. Anything not allocated stays in cash. No leverage; the posture's per-name cap is not raised.
- **One free parameter: the no-trade band** `b` in {0, 0.05, 0.10} of equity: a coin's position is
  only changed when its target differs from its holding by more than `b`. (Cuts turnover; nothing
  else.) **3 trials**, from the scope's reserve of 9, so the pass total becomes 3+6+3 = 12 of 30
  by distinct-parameter count.
- **Implementation:** a new strategy, `trend_ensemble`, written with a failing test first; it is
  not run until this PR merges.

## Benchmarks and costs

H0 as in the scope: equal-weight `crypto_wide` buy-and-hold and BTC buy-and-hold, **run with
guardrails off for every row compared** (a 20% halt cripples buy-and-hold: the 12-24 check showed
+45% vs +149%). Costs: the shipped crypto model, then re-run the survivor at **40, 76 and
120 bps** round trip (76 is the measured live figure).

## Kill criteria

The scope's, unchanged (mean OOS Sharpe < 0.3, retention < 50%, deflated skill below threshold,
fails to beat H0 on raw return net of costs, paired win rate vs H0 < 60%, OOS max drawdown > 35%),
plus: the excess return's block-bootstrap interval includes zero, its sign flips at 120 bps, or all
the gain sits in 2021. A result that wins only on drawdown is reported as **risk reduction, not
edge**, and does not advance. Survivorship (today's 17 survivors) makes every result an upper bound.

## If it survives

Forward holdout once, then size for $500-$1,000 (about $30-$60 a coin across 17 coins is below the
roughly $10 crypto minimum only if the coin count in trend is large; ALG-115 checks the minimums),
then supervised paper. Never overlapping another live session on the one paper account.

## Not doing

Wavelet, Kalman, HMM and Hurst variants (they re-parameterise a moving average), machine learning,
reinforcement learning, intraday anything (closed by H3), liquid-coin reversal, and pairs.

## Clarification (2026-12-25, before any H5 run)

The band is applied **relative to one equal slot** (a change is made only if the target differs from
the current weight by more than `b / N`), not relative to equity: with 17 coins a slot is at most
about 5.9% of equity, so a 5-10% equity band would forbid every trade. Exits to zero are never
blocked by the band. Sweeps and comparisons run with guardrails off, as stated under benchmarks.
