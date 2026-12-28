# Wide-basket check summary (1d, guardrails off)

## W1 (13 coins)

walk-forward: {'oos_sharpe': 0.04, 'retained_pct': None, 'profitable': '2/3', 'deflated': 0.01, 'fold_sharpes': '+0.31, +0.38, -0.59', 'chosen': 'fast=1, slow=50 | fast=1, slow=50 | fast=1, slow=50'}

| cost (round trip bps) | filter return % | Sharpe | max DD % | H0 return % | H0 Sharpe | H0 max DD % |
|---|---|---|---|---|---|---|
| shipped | 16.92 | 0.29 | 60.22 | -9.71 | 0.3 | 75.32 |
| 40 | 28.73 | 0.35 | 58.54 | -9.63 | 0.3 | 75.35 |
| 76 | 8.66 | 0.25 | 61.36 | -9.77 | 0.3 | 75.3 |
| 120 | -12.09 | 0.12 | 64.7 | -9.95 | 0.3 | 75.23 |
| 200 | -39.47 | -0.1 | 70.08 | -10.26 | 0.3 | 75.11 |

## W2 (11 coins)

walk-forward: {'oos_sharpe': -0.08, 'retained_pct': None, 'profitable': '2/3', 'deflated': 0.01, 'fold_sharpes': '+0.26, +0.34, -0.84', 'chosen': 'fast=1, slow=50 | fast=1, slow=50 | fast=1, slow=50'}

| cost (round trip bps) | filter return % | Sharpe | max DD % | H0 return % | H0 Sharpe | H0 max DD % |
|---|---|---|---|---|---|---|
| shipped | -6.41 | 0.17 | 67.28 | -27.9 | 0.25 | 80.38 |
| 40 | 3.45 | 0.23 | 65.83 | -27.86 | 0.25 | 80.42 |
| 76 | -12.65 | 0.13 | 68.03 | -27.94 | 0.25 | 80.36 |
| 120 | -29.94 | 0.01 | 70.92 | -28.03 | 0.25 | 80.29 |
| 200 | -52.54 | -0.21 | 75.44 | -28.19 | 0.25 | 80.16 |

## Per coin (descriptive only, shipped costs, pooled OOS)

| coin | filter return % | Sharpe | max DD % | hold return % | hold max DD % |
|---|---|---|---|---|---|
| BTC | 176.11 | 0.9 | 31.54 | 145.3 | 53.03 |
| ETH | 238.71 | 0.88 | 38.34 | 35.4 | 67.52 |
| LINK | -10.31 | 0.23 | 69.53 | 43.88 | 75.32 |
| LTC | -86.82 | -0.69 | 90.11 | -16.74 | 69.98 |
| BCH | -54.27 | -0.03 | 71.88 | 21.54 | 72.57 |
| DOGE | 35.55 | 0.42 | 76.94 | 2.63 | 85.16 |
| UNI | 50.02 | 0.45 | 61.63 | 18.24 | 87.06 |
| BAT | -84.96 | -0.63 | 90.42 | -81.23 | 87.32 |
| AAVE | 120.94 | 0.6 | 54.61 | 18.84 | 83.9 |
| GRT | 28.76 | 0.4 | 69.08 | -87.56 | 96.73 |
| SUSHI | -25.62 | 0.26 | 84.54 | -85.13 | 93.89 |
| AVAX | 32.56 | 0.4 | 75.11 | -71.26 | 90.12 |
| YFI | -57.52 | -0.08 | 79.96 | -70.12 | 88.55 |
