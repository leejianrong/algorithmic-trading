# Forward paper run: BTC+ETH 50-day filter (planned for 2026-12-28)

Pass 3 left one idea **inconclusive**: hold BTC and ETH while each is above its 50-day average, else
cash. Per the [pass-3 scope](crypto-research-pass-3-scope-2026-12-26.md), an inconclusive result goes
to a small forward paper run rather than more tuning. This fixes the run's terms before it starts.

## What it can and cannot show

About 12 weeks of a filter that flips roughly once a month per coin is **a handful of trades**. It
cannot prove an edge. It can show whether the live system behaves like the backtest (fills, the 25 bps
fee, slippage against the model, restarts) and whether the filter tracks or avoids a falling market.
A verdict on skill needs a far longer record.

## Terms (fixed now)

- **Strategy:** `sma_crossover --param fast=1 --param slow=50` (price above its 50-day SMA, long or
  cash), `BTC/USD,ETH/USD`, `--interval 1d`, `--market crypto`, `--max-position 0.5`. No exits.
- **Account:** reset to a small balance (owner's choice, $1,000 suggested) so sizing is the real
  scale: about $475 a coin, above Alpaca's roughly $10 crypto minimum. The session takes its cash
  from the account.
- **Start:** the first daily bar after launch (00:00 UTC). A fresh start enters immediately if both
  coins are already above their average.
- **Review date:** 12 weeks after the first live bar. Early stop only for a data outage or a bug.
- **Benchmark:** BTC+ETH buy-and-hold over the same days, from
  `trading backtest --strategy buy_and_hold ... --no-guardrails` (headroom fixed by ALG-127).
- **Report at the review:** equity and drawdown vs the benchmark, number of trades, realised cost
  per fill against the 5 bps slippage + 25 bps fee model, any halts or restarts.
- **Abort and flag the owner** if the session's drawdown exceeds 35% (the pass's bar) or realised
  slippage averages above 3x the model over 10 or more fills.

## Launch (after the account reset)

```bash
# ~/.config/trading-paper.env  (non-secret; keys come from Dopbase)
PAPER_MARKET=crypto
PAPER_SYMBOLS=BTC/USD,ETH/USD
PAPER_INTERVAL=1d
PAPER_STRATEGY=sma_crossover
PAPER_DATE=2026-12-28
PAPER_EXTRA_ARGS=--param fast=1 --param slow=50 --max-position 0.5

make paper-preflight          # keys, venue, alpaca extra
systemctl --user start trading-paper
make paper-status             # artifacts, journal tail
```

Never run `uv sync` or `make check` while it runs (they remove the `alpaca` extra); use
`uv run --no-sync`. Stop with `make paper-stop` (SIGTERM). One live session on the account at a time.
