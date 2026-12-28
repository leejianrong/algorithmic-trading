# Crypto wide-basket check of the 50-day filter: results (2026-12-28)

Run exactly as frozen in [the pre-registration](crypto-research-wide-basket-check-2026-12-28.md)
(ALG-129): 2 trials, pass-3 verdict rules, corrected H0, no tuning. Raw output and the summary table
are in `research/crypto-wide-basket/`; the harness is `scripts/wide_basket_run.py`. The holdout was
not looked at, because neither row survived.

## Verdicts

Both rows are **killed**. The ledger now counts 221 trials for the deflation.

| Row | Coins | OOS Sharpe (3 folds) | Pooled OOS return, filter vs H0 | Max DD, filter vs H0 | Excess return at 120 bps | Verdict |
|---|---|---|---|---|---|---|
| W1 | 13 | +0.04 (+0.31, +0.38, -0.59) | +16.9% vs -9.7% | 60% vs 75% | -12.1% vs -10.0%: **sign flips** | killed |
| W2 | 11 non-BTC/ETH | -0.08 (+0.26, +0.34, -0.84) | -6.4% vs -27.9% | 67% vs 80% | -29.9% vs -28.0%: **sign flips** | killed |

- **W1** is killed on the cost rule: it beats H0 at shipped costs (+26.6 points) but trails it at 120
  bps. Its Sharpe is near zero, its 95% bootstrap interval spans -1.2 to +1.9, and its deflated
  skill is 0.01. Its worst fold is the last one (-0.59), the same recent window where pass 3's
  BTC+ETH filter held up.
- **W2** is killed on Sharpe: the mean is below zero. The filter loses money after costs on the
  alts alone at every cost setting above 40 bps.

## Reading

- The filter does cut drawdown against buy-and-hold on both baskets (60% vs 75%, 67% vs 80%). That
  is **risk reduction, not edge**: the baskets lose money or barely make any either way, and a
  60-67% drawdown is far outside the 35% bar.
- The result is **concentrated in BTC and ETH** (descriptive, shipped costs, pooled OOS: BTC +176%,
  ETH +239%). Six of the other 11 coins lost money under the filter (LINK, LTC, BCH, BAT, SUSHI, YFI),
  and LTC, BAT and YFI lost more than half. The filter still beat holding on 9 of the 13 coins,
  mostly by losing less on coins that fell hard.
- Cost sensitivity bites hard here: W1 goes from +29% at 40 bps to -39% at 200 bps. The filter
  trades often on choppy alts, and small coins likely cost more than the model's BTC-sized costs.
- Per-coin rows are descriptive and selected nothing. No coin was added to or dropped from the
  forward run.

## What this changes

Nothing for the forward paper run (ALG-128): it stays BTC+ETH, which is the only place the filter
has looked good, and the filter has not generalised beyond them. That narrows how much the BTC+ETH
result should be trusted as a general property of crypto trend-following. The caveats from pass 3
stand: about one cycle, survivor coins, daily bars, and no span of this data unseen.
