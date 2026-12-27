# Pass 3 summary (BTC+ETH, 1d, guardrails off)

Buy-and-hold BTC+ETH, pooled 2022-06-06..2026-09-12: {'return_pct': 149.46, 'sharpe': 0.66, 'max_dd_pct': 60.45}

| run | strategy | OOS Sharpe | folds+ | retained % | deflated | chosen per fold |
|---|---|---|---|---|---|---|
| F0 | sma_crossover | 0.7 | 3/3 | 976.0 | 0.04 | fast=1, slow=50 | fast=1, slow=50 | fast=1, slow=50 |
| F1a | ema_cross | 0.42 | 2/3 | 107.0 | 0.52 | fast=10, slow=50 | fast=10, slow=50 | fast=10, slow=50 |
| F1b | ema_cross | 0.09 | 1/3 | 55.0 | 0.3 | fast=20, slow=100 | fast=20, slow=100 | fast=20, slow=100 |
| F1c | ema_cross | -0.23 | 1/3 | -40.0 | 0.75 | fast=50, slow=200 | fast=50, slow=200 | fast=50, slow=200 |
| F2a | macd_cross | 0.17 | 1/3 | 36.0 | 0.65 | fast=12, slow=26, signal=9 | fast=12, slow=26, signal=9 | fast=12, slow=26, signal=9 |
| F2b | macd_cross | 0.48 | 2/3 | 74.0 | 0.73 | fast=24, slow=52, signal=18 | fast=24, slow=52, signal=18 | fast=24, slow=52, signal=18 |
| F3 | donchian_breakout | 0.07 | 1/3 | 8.0 | 0.07 | n=20 | n=20 | n=20 |
| F4 | adx_trend | 0.43 | 2/3 | 345.0 | 0.01 | window=50, adx_period=14, threshold=20 | window=50, adx_period=14, threshold=20 | window=50, adx_period=14, threshold=25 |
| F5 | bollinger_reversion | 0.38 | 2/3 | 44.0 | 0.76 | n=20, k=2.5, gate=1 | n=20, k=2.5, gate=1 | n=20, k=2.5, gate=1 |
| F6 | stochastic_reversion | 0.73 | 2/3 | 364.0 | 0.05 | gate=0 | gate=0 | gate=0 |
| F7a | doji_reversal | 0.24 | 2/3 | 32.0 | 0.6 | defaults | defaults | defaults |
| F7b | engulfing_reversal | -0.04 | 0/3 | None | 0.02 | defaults | defaults | defaults |
| F7c | hammer_reversal | 0.32 | 2/3 | 61.0 | 0.02 | defaults | defaults | defaults |
| F8a | filter_with_exits | 0.71 | 3/3 | 249.0 | 0.35 | window=50, stop_atr=2 | window=50, stop_atr=2 | window=50, stop_atr=2 |
| F8b | filter_with_exits | 0.76 | 3/3 | None | 0.01 | window=50, trail_atr=3 | window=50, trail_atr=3 | window=50, trail_atr=3 |
| F8c | filter_with_exits | 0.85 | 3/3 | 200.0 | 0.72 | window=50, max_bars=20 | window=50, max_bars=20 | window=50, max_bars=40 |

## Pooled out-of-sample backtests (every grid member)

| run | member | return % | Sharpe | max drawdown % |
|---|---|---|---|---|
| F0 | sma_crossover {'fast': 1, 'slow': 50} | 223.95 | 0.98 | 34.69 |
| F1a | ema_cross {'fast': 10, 'slow': 50} | 79.15 | 0.58 | 41.85 |
| F1b | ema_cross {'fast': 20, 'slow': 100} | 68.42 | 0.56 | 25.37 |
| F1c | ema_cross {'fast': 50, 'slow': 200} | 138.47 | 0.84 | 23.07 |
| F2a | macd_cross {'fast': 12, 'slow': 26, 'signal': 9} | 52.31 | 0.46 | 42.65 |
| F2b | macd_cross {'fast': 24, 'slow': 52, 'signal': 18} | 119.42 | 0.73 | 38.21 |
| F3 | donchian_breakout {'n': 20} | 9.91 | 0.22 | 47.88 |
| F3 | donchian_breakout {'n': 50} | 94.75 | 0.66 | 33.04 |
| F3 | donchian_breakout {'n': 100} | 91.45 | 0.71 | 29.18 |
| F4 | adx_trend {'window': 50, 'adx_period': 14, 'threshold': 20} | 120.32 | 0.77 | 39.01 |
| F4 | adx_trend {'window': 50, 'adx_period': 14, 'threshold': 25} | 124.65 | 0.87 | 22.69 |
| F5 | bollinger_reversion {'n': 20, 'k': 2.0, 'gate': 0} | 12.42 | 0.23 | 46.35 |
| F5 | bollinger_reversion {'n': 20, 'k': 2.0, 'gate': 1} | 19.83 | 0.33 | 35.07 |
| F5 | bollinger_reversion {'n': 20, 'k': 2.5, 'gate': 0} | 3.38 | 0.15 | 39.94 |
| F5 | bollinger_reversion {'n': 20, 'k': 2.5, 'gate': 1} | 30.21 | 0.59 | 13.59 |
| F6 | stochastic_reversion {'gate': 0} | 116.49 | 0.7 | 47.8 |
| F6 | stochastic_reversion {'gate': 1} | 57.69 | 0.53 | 50.14 |
| F7a | doji_reversal {} | 18.17 | 0.28 | 29.99 |
| F7b | engulfing_reversal {} | -5.57 | 0.0 | 27.86 |
| F7c | hammer_reversal {} | 13.24 | 0.25 | 22.5 |
| F8a | filter_with_exits {'window': 50, 'stop_atr': 2.0} | 229.22 | 0.99 | 33.62 |
| F8a | filter_with_exits {'window': 50, 'stop_atr': 3.0} | 223.95 | 0.98 | 34.69 |
| F8b | filter_with_exits {'window': 50, 'trail_atr': 3.0} | 226.54 | 1.05 | 31.02 |
| F8c | filter_with_exits {'window': 50, 'max_bars': 20} | 137.16 | 1.01 | 22.65 |
| F8c | filter_with_exits {'window': 50, 'max_bars': 40} | 206.96 | 1.07 | 34.69 |
