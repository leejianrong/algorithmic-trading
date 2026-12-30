# What a $500-$1,000 live account changes (ALG-115)

Checked against Alpaca's own docs on 2026-12-30. Paper has run on $100k; the live account
will be $500-$1,000. Percent returns carry over. The rules below do not.

## Rules, with source

| Rule | What the page says | Source (page date) |
|---|---|---|
| Crypto minimum order | USD pairs: `10 / asset price`, so about $10 notional. 9 decimals. Max $200k per order. | docs.alpaca.markets/docs/crypto-trading-1 (undated) |
| Crypto order types | Market, limit, stop limit. Time in force `gtc` and `ioc`. 24/7. Not shortable. | same |
| Crypto margin | Non-marginable. Orders are checked against non-marginable buying power. | same |
| Crypto fee | Tier 1 (under $100k per 30 days): maker 0.15%, taker 0.25%. Charged in the asset you receive, posted end of day. | docs.alpaca.markets/docs/crypto-fees (updated about a month ago) |
| Fractional equity | Notional or fractional orders from $1, on over 2,000 equities. Market orders in normal hours; extended hours need limit orders. | docs.alpaca.markets/docs/fractional-trading (undated) |
| Pattern day trader | The $25,000 minimum and the PDT label are gone. Unlimited day trades under the intraday margin rule. A margin account typically needs $2,000 equity to hold intraday debits. | docs.alpaca.markets/us/docs/the-intraday-margin-rule (2026-11-24) |

## Not found, so not claimed

- Whether Alpaca offers a true cash account for equities, and its settlement cycle
  (T+1 or T+2). The docs pages read did not say. The `crypto` paper account reports
  multiplier 1 with shorting off, which only shows a non-margin setting exists.
- Good-faith-violation rules. A cash account that reuses unsettled sale proceeds can be
  restricted. Alpaca's pages read did not cover it.
- The v1 user-protection page (2025-09-24) still describes the old PDT regime. The
  2026-11-24 page supersedes it; I trusted the newer one.

Settle these with Alpaca (or a read of the account-types page) before any equity session
goes live.

## What this means for the sessions we run

- **Crypto daily 50-day filter, BTC+ETH (running now, $1,000, `--max-position 0.5`).**
  Runs as configured. Positions are about $500 each, far above the $10 minimum. A
  rebalance trade under $10 would be refused; at this position size that only happens on a
  tiny resize, and the engine already treats a refusal as a recorded rejection.
- **Cost drag.** Round trip is 2 x (fee + slippage). At the tier-1 taker fee and 5 bps
  slippage that is 60 bps, measured at about 76 bps. A $500 position costs about $3.80 per
  round trip. The drag scales with turnover: the card's figures were 4.8x equity per day
  on the old 5m equity run and 1.4x on crypto. I did not re-measure them here. At 1.4x a
  day, 38 bps a side would cost about 0.5% of equity daily, which would swamp any edge found so far.
  The daily filter trades a handful of times a year, so its drag is small.
- **5m equity run (retired).** Fractional $1 minimum is no obstacle at about $50 per
  position. It could not be run as configured on $1,000 until the cash-account and
  settlement questions above are answered: its turnover reuses sale proceeds within
  minutes. It is not planned.
- **Maker orders.** Tier-1 maker is 15 bps against 25 taker, but the engine only sends
  market orders and has no limit-fill model, so no maker saving may be assumed.
