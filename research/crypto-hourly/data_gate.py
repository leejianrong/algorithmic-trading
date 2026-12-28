"""ALG-130 data gate: hourly tape density over the OOS span (>= 0.95 or the coin is dropped)."""

from datetime import UTC, datetime, timedelta

from trading.calendar import CRYPTO_24_7
from trading.data.alpaca_adapter import AlpacaAdapter

a = AlpacaAdapter(calendar=CRYPTO_24_7, interval=timedelta(hours=1))
s, e = datetime(2022, 6, 6, tzinfo=UTC), datetime(2026, 9, 12, tzinfo=UTC)
expected = int((e - s) / timedelta(hours=1))
for sym in ("BTC/USD", "ETH/USD"):
    bars = a.get_bars(sym, s, e)
    ratio = len(bars) / expected
    print(
        f"{sym} bars={len(bars)} expected={expected} density={ratio:.3f} "
        f"first={bars[0].ts} last={bars[-1].ts} {'PASS' if ratio >= 0.95 else 'DROP'}"
    )
