# Hourly trend check summary (BTC+ETH, 1h, guardrails off)

## X1 (SMA 120 bars)

walk-forward: {'oos_sharpe': -2.54, 'retained_pct': None, 'profitable': '0/3', 'deflated': 0.0, 'fold_sharpes': '-2.22, -2.30, -3.09', 'chosen': 'fast=1, slow=120 | fast=1, slow=120 | fast=1, slow=120'}

| cost (round trip bps) | filter return % | Sharpe | max DD % | H0 return % | H0 Sharpe | H0 max DD % |
|---|---|---|---|---|---|---|
| 40 | -89.38 | -1.4 | 92.79 | 95.48 | 0.56 | 59.0 |
| 60 shipped | -97.76 | -2.47 | 98.4 | 95.19 | 0.56 | 58.98 |
| 76 | -99.34 | -3.31 | 99.51 | 94.96 | 0.56 | 58.97 |
| 120 | -99.97 | -5.47 | 99.98 | 94.32 | 0.56 | 58.93 |

## X2 (SMA 480 bars)

walk-forward: {'oos_sharpe': -0.18, 'retained_pct': None, 'profitable': '0/3', 'deflated': 0.18, 'fold_sharpes': '-0.20, +0.06, -0.39', 'chosen': 'fast=1, slow=480 | fast=1, slow=480 | fast=1, slow=480'}

| cost (round trip bps) | filter return % | Sharpe | max DD % | H0 return % | H0 Sharpe | H0 max DD % |
|---|---|---|---|---|---|---|
| 40 | 23.23 | 0.31 | 48.89 | 95.48 | 0.56 | 59.0 |
| 60 shipped | -30.8 | -0.1 | 55.7 | 95.19 | 0.56 | 58.98 |
| 76 | -56.31 | -0.42 | 70.17 | 94.96 | 0.56 | 58.97 |
| 120 | -87.44 | -1.29 | 91.03 | 94.32 | 0.56 | 58.93 |

## X3 (SMA 1200 bars)

walk-forward: {'oos_sharpe': 0.1, 'retained_pct': None, 'profitable': '2/3', 'deflated': 0.02, 'fold_sharpes': '+0.21, -0.06, +0.14', 'chosen': 'fast=1, slow=1200 | fast=1, slow=1200 | fast=1, slow=1200'}

| cost (round trip bps) | filter return % | Sharpe | max DD % | H0 return % | H0 Sharpe | H0 max DD % |
|---|---|---|---|---|---|---|
| 40 | 56.79 | 0.5 | 35.52 | 95.48 | 0.56 | 59.0 |
| 60 shipped | 7.76 | 0.21 | 45.23 | 95.19 | 0.56 | 58.98 |
| 76 | -14.0 | 0.03 | 52.54 | 94.96 | 0.56 | 58.97 |
| 120 | -53.84 | -0.46 | 68.6 | 94.32 | 0.56 | 58.93 |

