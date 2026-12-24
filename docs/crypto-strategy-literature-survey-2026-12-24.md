# Crypto strategy survey for a long-only spot test bench (2026-12-24)

Constraints: long-only spot, Alpaca, ~19 liquid coins, daily to hourly bars, round trip ~76 bps (25 bps/side fee + ~13 bps slippage), $500-$1000 account. Bar: beat buy-and-hold net of costs, out of sample. "No edge" is acceptable.

Method note: I ran ~10 web searches (snippets and abstracts, not full-text reads) and filled the rest from background knowledge. Items marked [memory] were not checked in this pass. Numbers quoted from summaries (not the papers) are flagged.

## 0. Cost arithmetic (decides most of this)
- 76 bps per round trip. A coin traded 24 round trips a year pays ~18%/yr; 12 pays ~9%; 4 pays ~3%. Daily-or-faster signals with >1 trade/month per coin need gross edge well above that.
- Crypto buy-and-hold is a very high bar in bull samples and a very low one in bear samples. A trend filter that mostly sidesteps drawdowns can win on Sharpe/drawdown but lose on CAGR. Pre-register which of the two counts.
- Most published "survives costs" claims use 5-20 bps/side on perps or top-tier venues, 3-10x cheaper than here. Treat them as upper bounds.
- At $500-$1000, 19 coins gives ~$25-50 per position. Fractional shares are fine, but minimum order sizes and rounding matter. Capacity is a non-issue; diversification across 19 coins is mostly illusory (pairwise correlations are high, one factor dominates).

## 1. Classic families

| Family | Mechanism / counterparty | Sketch on bars | Free params | Evidence quality | At 76 bps, $500 |
|---|---|---|---|---|---|
| Time-series trend (MA/Donchian/TSMOM) | Slow-moving retail attention, under-reaction, herding; counterparties are contrarian/dip buyers and late sellers. Long-only gets the cash-in-bear benefit. | Hold coin if close > N-day high-channel (or price > MA), else cash. Ensemble over lookbacks. | 1 (single lookback) up to ~3 (ensemble bounds, vol target) | Medium. Several papers agree on sign, but samples are short (2015-2025, ~2 bull/bear cycles), heavy snooping. | Turnover low (4-12 RT/yr), so the best fit for these costs. Main risk is whipsaw in ranges. |
| Cross-sectional momentum | Same, plus attention flows into winners. | Rank 19 coins by 1-4 week return, hold top k. | 2-3 (lookback, hold, k) | Low-medium. Liu-Tsyvinski-Wu find momentum in 1-4 week windows, stronger in large coins; other work finds it stronger in small coins; Han/Kang/Ryu find CS momentum weak vs TS. Alpha concentrated in short leg and bull markets (Fieberg et al. 2024). | Long-only loses the short leg. High turnover. Likely fails. |
| Short-term reversal / mean reversion | Liquidity provision: you are paid for absorbing forced or noisy flow; counterparty is the impatient seller. | Buy coin down >x% over 1-5 days, exit on reversion. | 2-3 | Medium for existence, low for tradability. Reversal is strongest in small illiquid coins; the largest, most liquid coins show daily momentum instead (Riksbank WP 413; "Up or down?" 2021). Your 19 tape-dense coins are the wrong end of that distribution. | Edge per trade is typically below 76 bps for liquid coins. As a taker you are the one paying for liquidity. Skip. |
| Volatility targeting / risk parity | Not alpha: reduces exposure when vol is high; relies on vol clustering and a weak vol-return relation. Counterparty is none, it is a leverage-timing effect. | Weight = target_vol / EWMA_vol, capped at 1 (no leverage). | 1-2 (target, EWMA span) | Medium for risk reduction (vol clustering is robust), low for return improvement in crypto. | Rebalancing daily is expensive; use bands. Long-only capped at 1 means mostly de-risking into cash. |
| Carry (funding, basis, staking) | Paid by leveraged longs. | Short perp + long spot. | n/a | Medium-high that it existed, falling over time. | OUT OF SCOPE (needs shorting/perps). |
| Pairs / cointegration | Relative-value; counterparty is temporary imbalance. | Spread z-score, trade the convergence. | 3-5 (formation window, entry/exit z, hedge ratio) | Low. Tadi & Kortchemski (arXiv 2109.10662, 2021) critique earlier work for ignoring costs and selection bias; other results come from theses with 16-week samples; IEEE 2020 finds high parameter sensitivity. | Needs a short leg. Long-only can only buy the cheap side, which collapses into a noisy reversal bet. Skip. |
| On-chain / sentiment | Information about holder behaviour (MVRV, exchange flows, funding, social volume). | Threshold or z-score on a daily series. | 1-3 plus data-vendor risk | Low. Mostly in-sample, regime-specific, vendor series are revised, mostly BTC/ETH only. I did not find strong OOS evidence in this pass. | Free data is limited and not point-in-time. Skip for pre-registration. |
| Calendar / intraday seasonality | Time-of-day liquidity and US-session flow. | Hold only certain hours or weekdays. | 1-3 | Low. Baur et al. (Finance Research Letters 2019, 15M obs, 7 exchanges): time-specific anomalies but no persistence. MDPI JRFM 2025/26 (Kraken hourly 2016-2025): in-sample ranks and OOS profit are distinct, no uniform effect. Shen & Urquhart (Financial Review 2022) find intraday TS momentum in high-volume/vol sessions, but intraday trading cannot afford 76 bps. | Fails on costs. Skip. |

## 2. Advanced methods

| Method | Mechanism | Sketch | Free params | Evidence | Verdict at these costs |
|---|---|---|---|---|---|
| Wavelet denoising / multi-resolution | Separates trend from noise by scale; same information as a moving average family but with boundary-effect and look-ahead traps (non-causal transforms leak the future unless done on an expanding or windowed causal basis). | Causal (decimation-free) wavelet smooth of log price; trade the slope sign. | 3+ (wavelet, level, threshold) | Low. I found no credible OOS crypto trading result; the hits were Hurst/LOB-input papers and an equity-transformer paper. | Adds look-ahead risk and parameters for roughly the same signal as an MA. Skip, or test only as a robustness variant of trend. |
| Kalman filter (local level/trend) | Optimal smoother under a random-walk-plus-noise model; equivalent to an adaptive EMA. | State = level+drift; hold if drift > k sigma. | 2 (process/obs noise ratio, threshold) | Low as a standalone strategy (found only as an input smoother in LOB papers). | A principled EMA with adaptive gain. Worth one variant inside trend, not a separate family. |
| HMM / regime switching | Latent bull/bear or high/low-vol states. | 2-state HMM on returns, hold when P(bull) > p. | 2 states plus threshold; fit is unstable | Low-medium. Regime-switching GARCH fits well in-sample; VaR results are sensitive to window length. Filtered probabilities flip late, and re-fitting causes label switching. | A simple vol/drawdown gate gets most of the benefit with 1-2 parameters. |
| GARCH-family volatility forecasting | Vol clustering. | Fit GARCH(1,1) on trailing window, forecast next-day vol. | 3 fitted, 1 window | Medium-high for forecasting vol (a plain GARCH is hard to beat on Bitcoin, arXiv 2010.07402). Not evidence of return prediction. | Useful as the sizing input to vol targeting. EWMA is nearly as good and has 1 parameter. |
| Hurst / fractal | Persistence vs anti-persistence. | Rolling H > 0.5 enables trend, < 0.5 mean reversion. | 2 (window, threshold) | Low. R/S estimates are biased to spurious long memory at crypto sample sizes (arXiv 2009.05652). | Noisy estimator, small gain. Skip. |
| Spectral / cycle methods (FFT, SSA) | Dominant cycle. | Detect period, trade phase. | 3+ | Low [memory]. Crypto has no stable cycle. | Skip. |
| ML (GBM, LSTM, transformers) | Learns nonlinear combos of price/volume features. | Walk-forward GBM on ~20 features, trade top decile. | 10-100+ incl. hyperparameters | Mixed. CTREND (Fieberg et al., JFQA 2025, >3,000 coins, ML-aggregated trend signals) reports cost-resilient cross-sectional returns, including in large coins, but a 2026 replication-style critique (arXiv 2611.01951) says the cost robustness depends on implementation rules and the universe. Deep nets on crypto are widely reported with in-sample or single-window gains [memory]. | Long-only, 19 coins, ~3k daily bars per coin: not enough data for deep nets. Only a very regularised linear/GBM aggregation of known trend features is plausible, and it still needs a long-short book to shine. Skip. |
| Reinforcement learning | Policy learned from reward. | PPO on features, action = target weight. | Very many | Low. Gort et al. (arXiv 2209.05559, 2022) say prior DRL crypto papers likely overfit; their own test is one ~2-month window, author-reported. | Skip. |
| Hawkes processes | Self-exciting order arrival, microstructure. | Intensity of trades or jumps. | 3-5 | Low for bar-level trading [memory]. Needs tick data. | Skip (wrong data frequency). |
| Optimal execution (Almgren-Chriss, maker orders) | Reduces cost, not an alpha. | Post limit orders instead of taking; slice. | 1-2 (patience, price offset) | Medium [memory]: the maker/taker fee gap is real. | At $500 the impact term is nil; the fee term (25 bps taker) is the big lever. If Alpaca's maker fee is lower, maker execution is the one change that could move many strategies across breakeven. Needs fill-probability and adverse-selection measurement. |
| Portfolio construction: HRP, Black-Litterman, shrinkage Kelly | Diversification and sizing. | Inverse-vol or HRP weights over 19 coins; fractional Kelly of a trend signal. | 1-2 | Medium for HRP/inverse-vol being robust vs mean-variance [memory: Lopez de Prado 2016]; low for Black-Litterman (needs views you do not have). Kelly is fragile to mean estimates. | Equal-weight or inverse-vol is the honest baseline (DeMiguel et al. 1/N result [memory]). With one dominant factor across coins, HRP buys little. |

## 3. Flags on the literature
- Survivorship: universe-wide studies (3,000+ coins) include dead coins in some datasets but not others, and large-cap-only samples chosen with hindsight (your 19 coins are probably today's survivors) overstate trend and momentum returns. State this in the pre-registration.
- Snooping: ~2 market cycles, thousands of papers, many parameter grids. Effective independent samples are small. Zarattini/Pagani/Barbon "Catching Crypto Trends" (SFI RP 25-80, 2025; ideas.repec.org/p/chf/rpseri/rp2580.html) reports Sharpe >1.5 and ~11-14% alpha vs BTC for long-only Donchian ensembles; I only saw secondary summaries (figures differ between them), no code released, and it is a practitioner-authored paper. It is the closest match to this bench and still needs replication here.
- Cost assumptions: often 4-10 bps; the bench's 76 bps is 7-19x higher.
- Bull-market dependence: Fieberg et al. (IRFA 2024) report abnormal momentum returns mainly in bull markets, fading over time, with substantial costs.
- Single-source claims (arXiv 2602.11708, Sharpe 2.41, 4 bps fee incl. perps/funding): ignore for this venue.

## 4. Ranked shortlist to pre-register
Each is one mechanism, at most 3 free parameters, evaluated net of 76 bps (and sensitivity at 40 and 120 bps), against buy-and-hold of the same universe equal-weighted AND against BTC buy-and-hold, with a block-bootstrap CI on the excess Sharpe/return and trial-count deflation.

1. **Long-only Donchian/MA trend ensemble per coin, daily, cash when flat.** Params: (a) lookback set fixed in advance (e.g. 20/50/100/200, no tuning), (b) exit-channel ratio, (c) rebalance band. Mechanism: under-reaction and herding. Kill: net CAGR and Sharpe do not beat the equal-weight B&H over the held-out period, OR the excess-return bootstrap CI includes zero, OR the result flips sign when the cost goes from 76 to 120 bps, OR it works only in the 2020-21 bull. If it merely cuts drawdown at lower CAGR, report that as "risk reduction, not edge".
2. **Inverse-volatility sizing with a cap of 1 (no leverage) on candidate 1.** Params: EWMA span, target vol (2). Mechanism: vol clustering, de-risk before crashes. Kill: vol targeting does not improve net Sharpe or max drawdown vs candidate 1 unscaled after the extra rebalancing cost; or turnover adds more than ~1% a year.
3. **Cost-aware execution overlay: no-trade band plus maker-limit entry.** Params: band width, limit offset (2). Mechanism: pay the spread/fee gap less, no alpha claim. Needs fill-rate and adverse-selection measurement in paper. Kill: realised cost saving under 15 bps per round trip after counting missed fills, or missed-fill opportunity cost exceeds the fee saved.
4. **Market-level regime gate: hold the basket only when BTC is above its 100-200 day MA and realised vol is below its trailing median.** Params: MA length, vol window (2; this is the cheap stand-in for HMM and Kalman). Mechanism: crypto-wide beta is the dominant factor; avoid bear regimes. Kill: it does not beat candidate 1 applied to the same universe, or time-in-market drops so low that return falls below B&H with no drawdown gain.
5. **Weekly cross-sectional momentum, long-only top-k of 19 coins.** Params: lookback (1-4w, fixed 4w), holding (1w), k (3). Mechanism: attention flow into winners among large caps. Ranked last because the long-only version drops the short leg where much of the alpha is, and turnover is high. Kill: annual turnover above ~15 round trips per slot makes net excess return non-positive at 76 bps, or top-k does not beat the equal-weight universe by more than the cost.

Expectation, stated plainly: the most probable outcomes are (1) a trend/regime filter that reduces drawdown with similar or lower CAGR than B&H in bull-heavy samples, and (2) no net-of-cost edge for anything fast. Do not treat a drawdown-only win as meeting the stated bar.

## Skip list
- Cross-sectional or intraday reversal on liquid coins (edge is in illiquid coins and below costs).
- Pairs/cointegration (needs shorting; long-only version is an unhedged reversal bet).
- Carry/funding/basis (needs perps).
- Hourly or intraday trend, hour-of-day seasonality (turnover vs 76 bps).
- Deep learning, RL, transformers (too little data, overfitting record, parameters in the thousands).
- Hawkes, order-flow models (need tick/LOB data).
- Wavelet and spectral methods as standalone families (extra parameters and look-ahead risk, no OOS crypto evidence found); Hurst gating (biased estimator).
- On-chain/sentiment (non-point-in-time data, BTC/ETH only, weak OOS evidence).
- Black-Litterman, full Kelly (you have no reliable views or mean estimates).

## Sources
- Liu, Tsyvinski, Wu, Common Risk Factors in Cryptocurrency (JF 2022): https://www.nber.org/papers/w25882.pdf
- Fieberg et al., Trend Factor for the Cross Section of Crypto Returns (JFQA 2025): https://jfqa.org/wp-content/uploads/2024/09/24955-trend-factor-cross-section-crypto-returns.pdf
- Replication critique of CTREND (arXiv 2611.01951): https://arxiv.org/pdf/2611.01951
- Zarattini, Pagani, Barbon, Catching Crypto Trends (SFI 25-80, 2025): https://ideas.repec.org/p/chf/rpseri/rp2580.html
- Han, Kang, Ryu, TS and CS momentum in crypto: https://acfr.aut.ac.nz/__data/assets/pdf_file/0009/918729/Time_Series_and_Cross_Sectional_Momentum_in_the_Cryptocurrency_Market_with_IA.pdf
- Riksbank WP 413, volume and liquidity provision in crypto (2022): https://www.riksbank.se/globalassets/media/rapporter/working-papers/2022/no.-413-trading-volume-and-liquidity-provision-in-cryptocurreny-markets.pdf
- Up or down? Reversal, momentum, liquidity in crypto (IRFA 2021): https://ideas.repec.org/a/eee/finana/v78y2021ics1057521921002349.html
- Tadi & Kortchemski, dynamic cointegration pairs trading in crypto (2021): https://arxiv.org/abs/2109.10662
- Baur et al., Bitcoin time-of-day/day-of-week effects (FRL 2019): https://econpapers.repec.org/RePEc:eee:finlet:v:31:y:2019:i:c:p:78-92
- Shen & Urquhart, Bitcoin intraday time-series momentum: https://centaur.reading.ac.uk/100181
- Horserace of Bitcoin volatility models (arXiv 2010.07402): https://arxiv.org/pdf/2010.07402
- Wavelet-based Hurst on crypto (arXiv 2009.05652): https://arxiv.org/pdf/2009.05652
- Gort et al., DRL crypto and backtest overfitting (arXiv 2209.05559): https://arxiv.org/pdf/2209.05559
- Bui & Nguyen trend following (arXiv 2602.11708, unverified single source): https://arxiv.org/pdf/2602.11708
