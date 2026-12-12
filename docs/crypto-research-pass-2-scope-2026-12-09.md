# Crypto research pass 2 — scoping (2026-12-09)

> **Status: caps confirmed by the owner 2026-12-12; frozen once this PR merges. Nothing here has been run.** Per
> [`research-playbook.md`](research-playbook.md) §1-2, every choice below is meant to
> be fixed *before* any result is seen. Once frozen, this file is not edited; deviations
> go in a dated addendum.
>
> **Why a second pass.** Pass 1 ([`crypto-research-pass-results-2026-09-13.md`](crypto-research-pass-results-2026-09-13.md)
> and the `-mean-reversion` sibling) killed `sma_crossover`, `momentum` and `mean_reversion`
> on `crypto10` at 1d, and `cross_sectional` at step 3 for structural underpowering. Pass 2
> does **not** re-run those. It exists because (a) the owner is moving focus to crypto, and
> (b) pass 1 left named gaps: a wider universe (ALG-88), a different mechanism, and a
> genuinely unseen out-of-sample slice. If pass 2 also finds nothing, **"no edge found,
> hold the benchmark" is a valid and expected-likely result**, not a failure of the project.

## 0. Prerequisites (do before any research number is produced)

| Card | Why it blocks |
|---|---|
| ALG-89 | `SHARE_PRECISION` dust-rounding can silently block a full crypto exit, corrupting exactly the long-or-cash transitions these strategies depend on. Fix crypto-scoped, or detect and report. |
| ALG-88 | Builds the wider named basket (from ADR-0073's 19 tape-dense names). Without it any cross-sectional test is underpowered again. |
| ALG-96 | Only needed before the paper stage (step 9), not the backtest stages. |

## 1. Hypotheses (one mechanism each, named counterparty)

Long-only spot, daily bars. No shorting, perps or funding-rate trades: the bench has no
shorting (ADR-0011) and Alpaca offers no perps, so the "funding-rate arbitrage" idea is
**out of scope, not untested**.

**H0 — the benchmark every candidate must beat (not SPY).** Equal-weight `crypto_wide`
buy-and-hold, and BTC/USD buy-and-hold. A crypto strategy that beats SPY by holding
crypto beta is not alpha. Paired win rate (ADR-0084) is computed against these.

**H1 — Single-window trend filter (BTC, ETH).** Long when price is above one long moving
average, else cash. *Counterparty:* late, retail-driven momentum chasers who sell into
bottoms. One free parameter (window), swept over a 3-value grid; pass 1's `sma_crossover`
had two. **Owner decision (2026-12-12): it must beat buy-and-hold on raw return**, out of
sample, not merely cut drawdown. Be aware this is a hard bar for a trend filter: it sits
in cash through part of every bull run, so it tends to win on drawdown and lose on return.
Expect H1 to be killed on this criterion; that is a result, not a problem.

**H2 — Cross-sectional momentum on the wider universe.** Rank by trailing return, hold
top-K at monthly cadence. *Counterparty:* slow-moving attention in mid-cap coins.
Re-opens the pass-1 step-3 kill **only if** ALG-88's universe gives >= 30 trades per
parameter (the playbook's power floor; pass 1 had 11.2).

**H4 — Other coins, as one family (exploratory).** Owner wants to look beyond BTC/ETH.
With ~19 coins, the best-looking one will look good by chance alone, so the rule is:
**the same H1 parameters on every coin, no per-coin tuning, and the whole distribution is
reported** (how many of the 19 beat their own buy-and-hold, not which one won). The
family only advances if a clear majority beat buy-and-hold net of costs out of sample.
A single standout coin is a lead for a *new* pre-registered hypothesis, never a result.
Labelled exploratory in the writeup; it spends its own trial budget (section 2).

**H3 — Cost-feasibility check for anything faster than daily.** Not a strategy. Compute
break-even edge per round trip from the ADR-0060/0063 crypto cost model (fee taken in
quantity, ~22 bps fee + 5 bps slippage assumed per side, to be re-read from code) and
state the minimum gross edge a 5m-1h strategy would need. If it exceeds anything plausible,
intraday is closed with a number, not a vibe.

## 2. Frozen choices

- **Data:** `--source alpaca`, real data only, never `--source synthetic` for any result.
  History starts 2021-01-01. Pass 1 already consumed data through **2026-09-12**.
- **Universe:** `crypto10` for H1 (BTC, ETH only needed); ALG-88's wide basket for H2.
  Both carry survivorship bias (venue + hindsight); every result is an upper bound.
- **Interval:** 1d.
- **Costs:** the shipped crypto model, unchanged. No tuning to flatter results.
- **Out-of-sample:** two layers. (1) Walk-forward folds on 2021-01-01..2026-09-12, 2-3
  folds (no bar cache on the Alpaca adapter, so every trial re-fetches; keep grids small).
  (2) **Forward holdout: bars from 2026-09-13 onward, untouched by any prior pass.**
  Roughly 3 months now, growing. Look at it **once**, at the end, for survivors only.
  Do not tune on it.
- **Trial budget: hard cap of 30 new trials for the whole pass** (ledger carries 71, so
  cumulative stays <= 101 and deflation stays meaningful). Allocation: H1 3, H2 8,
  H4 10, reserve 9 for reruns after a bug. Every trial goes to the shared ledger
  (`research/kan642_trial_ledger.jsonl`). The cap does not reset and is not raised
  silently: going past 30 needs a dated addendum giving the reason, and the report must
  then say the pass overran its budget. Why 30: pass 1 spent about 47 trials and found
  nothing, and the deflation penalty grows with count, so a smaller pass that is
  pre-declared beats a larger one that drifts.
- **Drawdown limit (recommended, owner to confirm): out-of-sample max drawdown <= 35%,**
  roughly the S&P 500's worst in the 2020 crash (about -34%). This is a candidate
  filter, not a promise: crypto buy-and-hold has drawn down 60-75% and a surviving
  strategy can still exceed 35% live. For real capital, size so that a drawdown of
  **1.5x the backtest worst case** is a loss you can sit through, and treat the live
  paper kill as 1.25x the backtest max drawdown, checked over the pre-committed duration.
- **Kill criteria (pass 1's, so the bar does not move):** mean OOS Sharpe < 0.3, IS to
  OOS retention < 50%, or cumulative deflated significance below the playbook threshold.
  Added: **fails to beat H0 on raw return net of costs** (owner decision), **paired win
  rate vs H0 < 60%**, or **OOS max drawdown > 35%**.
- **Regime caveat to state in the writeup:** ~5.7 years is roughly one crypto cycle.
  A pass cannot distinguish "no edge" from "not enough regimes"; report it as such.

## 3. Sequence

1. Freeze this doc (owner edits, then PR).
2. ALG-89 and ALG-88 land.
3. Step 3 cheap kill tests for H1 and H2, then H3 cost memo.
4. Survivors: in-sample sweep, one walk-forward, deflation, robustness battery.
5. Survivors only: forward-holdout look, then supervised paper incubation (playbook 9)
   on the always-on PC after ALG-96. Never overlap with the equity incubation (ALG-90):
   one Alpaca paper account, one live session at a time.

## 4. Decisions (owner, 2026-12-12)

1. A candidate must beat buy-and-hold on raw return. **Decided** (now a kill criterion).
2. BTC/ETH-only is acceptable, and other coins are wanted. **Decided** (H1 on BTC/ETH,
   H4 for the wider family with the no-per-coin-tuning rule).
3. Drawdown tolerance: owner unsure; **35% OOS cap recommended** (about the S&P's worst).
   **Confirmed 2026-12-12.**
4. Trial cap: owner unsure; **30 new trials recommended.** **Confirmed 2026-12-12.**

Single asset caveat for item 2: BTC alone yields few independent trades, so an H1 result
on BTC/ETH can fail the power floor (30 trades per parameter) for reasons unrelated to
the idea. If it does, report "underpowered", not "killed".
