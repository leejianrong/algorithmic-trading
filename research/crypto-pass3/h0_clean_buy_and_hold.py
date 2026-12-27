from datetime import UTC, datetime, timedelta

from trading.calendar import CRYPTO_24_7
from trading.data.alpaca_adapter import AlpacaAdapter

a = AlpacaAdapter(calendar=CRYPTO_24_7, interval=timedelta(days=1))
s, e = datetime(2022, 6, 6, tzinfo=UTC), datetime(2026, 9, 12, tzinfo=UTC)
bars = {sym: a.get_bars(sym, s, e) for sym in ("BTC/USD", "ETH/USD")}
for sym, b in bars.items():
    print(
        sym, len(b), b[0].ts.date(), b[0].open, b[-1].close, f"{b[-1].close / b[0].open - 1:+.1%}"
    )
# 50/50, no rebalance, buy at first open, hold to last close
for cost in (0.0030, 0.0038, 0.0060):  # one-way cost: 60/76/120 bps round trip -> half each side
    r = sum(0.5 * (b[-1].close * (1 - cost) / (b[0].open * (1 + cost))) for b in bars.values()) - 1
    print(f"round trip {cost * 2 * 1e4:.0f} bps  ->  {r:+.1%}")
# max drawdown of the 50/50 buy-and-hold (value path, no rebalance)
n = min(len(b) for b in bars.values())
peak = 0
mdd = 0
for i in range(n):
    v = sum(0.5 * b[i].close / b[0].open for b in bars.values())
    peak = max(peak, v)
    mdd = max(mdd, 1 - v / peak)
print(f"max drawdown {mdd:.1%}")
