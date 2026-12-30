# Build history

The running, dated log of what has been built and measured, moved out of
`CLAUDE.md` so the agent brief stays short. It is a history, not a spec: **when
it disagrees with the code, the code wins.** Decisions live in
[`adr/`](adr/); append new entries here (newest last), not in `CLAUDE.md`.

As of this writing:

- **Done and tested:** the scaffold and quality gates; core value types
  (`types.py`) and DI seams (`interfaces.py`); **V1 — a working backtest**: the
  event-driven `Engine` (`engine.py`), `SimulatedBroker` (`broker.py`, next-open
  fills + slippage/commission + funding rejection), the cached `YFinanceAdapter`
  (`data/yfinance_adapter.py`) and in-memory `FakeAdapter`, a minimal report
  (`report.py`), and the `trading backtest` CLI (`cli.py`); and **V2 — target-weight
  sizing** (`sizing.py`, resolves `TargetWeight` → fractional-share rebalance
  orders), the `sma_crossover` and `equal_weight` strategies plus `buy_and_hold`
  baseline (`strategies/`), and a fill blotter on `BacktestResult`. Fast tests
  green; `trading backtest` runs end to end for all three strategies.
- **Offline data:** a deterministic **synthetic** GBM adapter (`data/synthetic.py`,
  ADR-0012) drives the whole stack without a network — `trading backtest --source
  synthetic` and `trading gen-data`. All three strategies verified end to end on it.
  **Range-independent since ADR-0030:** there is one canonical series per
  `(symbol, seed, params, frequency)` anchored at a fixed `EPOCH` (1990-01-01), and a
  request is a *slice* of it — a bar is a pure function of its absolute position, drawn
  from a counter-based `blake2b` + Box-Muller stream, so overlapping ranges agree on
  every shared timestamp. Before that the adapter reseeded per call and walked from the
  requested `start`, so two different spans came back byte-identical (which made a
  synthetic walk-forward a null test) and `paper --live --source synthetic` walked from
  year 1 to price a 2022 bar at `1.5e+81`. Costs, both documented in the module: the
  price level walks from the epoch (`O(bars from the epoch)`, ~20 ms/symbol, memoized
  per instance), and bars before 1990 do not exist (a `datetime.min` request is
  clipped, which is what the paper feed does). Intraday is a Brownian bridge onto the
  daily close, so 1h/30m/5m/1m agree with 1d at every session close.
- **V3 — enforced risk guardrails:** `RiskConfig` + a stateful `Guardrails`
  (`risk.py`, ADR-0013) sit on the engine's order path, enforced by default
  (`--no-guardrails` opts out): a per-symbol position cap and a gross-exposure cap
  clamp over-cap buys (net of same-bar committed exposure), and a latching
  drawdown / daily-loss kill switch blocks new entries while still allowing exits.
  `BacktestResult` carries `clamps` + merged `rejections` + halt state; the report
  surfaces them. Fast tests green.
- **V4 — performance report, exposure & benchmark:** `metrics.py` computes total
  & annualized return, Sharpe (Q17), max drawdown, win rate, and avg/peak exposure
  (`PerformanceMetrics` via `compute`). The engine records per-bar gross exposure
  on each `EquityPoint`; the report renders the full metrics block, writes an
  `exposure` column (+ aligned `benchmark_equity` when enabled) to the CSV, and an
  optional lazy-matplotlib PNG. The CLI gains `--benchmark SYMBOL` (unconstrained
  buy-and-hold, offline-capable) and `--plot/--no-plot`. Fast tests green.
- **V5 — paper mode:** the per-bar loop body is a shared `Engine._step` (with
  `_RunState`/`_finalize`) that both backtest (`Engine.run`) and paper
  (`PaperSession`, `engine.py`) drive, so the modes can't fork (ADR-0002/0014);
  backtest stays byte-identical. A `Clock` seam (`clock.py`: `WallClock` /
  `ImmediateClock` / `FakeClock`) and a completed-bars `RecentWindowFeed`
  (`data/recent_window.py`) feed paper; the loop processes each newly completed
  bar once (idempotent), logs a `BarOutcome`, and sleeps until the next is due. The
  `trading paper` CLI mirrors `backtest` plus `--live/--once` (default `--once`
  replays offline and terminates; persists a session log, `paper_state.json`, and
  the equity CSV). Fast tests green (parity, completed-bars-only, halt parity).
- **Offline enhancement batch:** three parallel, offline-verified additions.
  **Strategies** — `momentum` (time-series trailing-return) and `mean_reversion`
  (RSI oversold/recovery) join the registry, with `rsi`/`rolling_std`/`bollinger`
  in `strategies/indicators.py`; both long-or-flat, transition-driven, no look-ahead.
  **Parameter sweep** — `sweep.py` (`run_sweep`) + the `trading sweep` CLI expand a
  param grid (optional per-window walk-forward) over `Engine.run` as a pure outer
  loop, ranked by Sharpe/total return, writing a CSV (ADR-0016). **Vol-target risk +
  richer metrics** — opt-in `RiskConfig.target_volatility` (CLI `--target-vol`) scales
  the effective gross-exposure cap by realized-vs-target vol inside `Guardrails`, off
  by default (ADR-0015); `metrics.py` adds Sortino, Calmar, and turnover to the report.
  Fast tests green.
- **Alpaca milestone — live paper trading + real data (offline-verified):** an
  `AlpacaClient` seam (`data/alpaca_client.py`, ADR-0017/0018) with our-own-types
  DTOs, a `FakeAlpacaClient` for the fast layer, and a lazy `RealAlpacaClient` over
  the optional `alpaca-py` SDK (kept out of the locked deps; a mypy override only).
  On it: `AlpacaAdapter` (`data/alpaca_adapter.py`, adjusted daily bars) and
  `AlpacaBroker` (`brokers/alpaca.py`, ADR-0020) — a submit-then-poll paper broker
  that reconciles its `Portfolio` from the Alpaca account (authoritative, not
  byte-identical to backtest). Wired into the CLI: `--source alpaca`,
  `trading paper --broker alpaca --live`. Shipped alongside a **CSV**
  bring-your-own-data source (`data/csv_adapter.py`, `--source csv`) and **per-sector
  exposure caps** (`RiskConfig.sector_map` + `max_sector_exposure`, CLI
  `--max-sector-exposure`/`--sector-map`, ADR-0019). Integration also fixed a
  pre-existing guardrail-clamp bug (a sub-precision positive allowance rounding to a
  zero-qty order now rejects; regression-tested). Fast tests green.
- **Roadmap milestone — raw/adjusted split, intraday, web dashboard (offline-verified):**
  three parallel lanes off settled foundations, integrated behind one CLI PR.
  **Raw-vs-adjusted price policy** (ADR-0021) — the price notion is now an explicit
  per-mode policy carried by the feed: backtest asks for split/dividend-adjusted
  total-return prices (ADR-0008, unchanged), the paper/live feed asks for RAW actual
  quotes so the strategy decides and marks in the same dollars `AlpacaBroker`
  reconciles from the account. `AlpacaAdapter.get_bars` honors the per-call `adjusted`
  flag; `RecentWindowFeed` defaults to raw; yfinance/csv stay adjusted-only and error
  with guidance. **Intraday / bar-frequency abstraction** (ADR-0022, `frequency.py`) —
  a `Frequency` value (label/delta/`periods_per_year`); the interval is an
  adapter-construction property, so `DataAdapter.get_bars` and `Engine._step` are
  untouched and daily runs stay byte-identical. `SyntheticAdapter` generates sub-daily
  session-window bars (START-stamped), `recent_window.interval_is_complete` gates a
  bar until `ts+interval`, `PaperSession` wakes on the interval boundary, and
  `metrics.compute` annualizes by `periods_per_year`. Real intraday via Alpaca is
  wired behind a creds/SDK-gated integration test. **Web dashboard** (ADR-0023,
  `dashboard/`) — reads a run's canonical machine-readable `result.json`
  (`report.result_to_dict`/`write_result_json`, `RESULT_SCHEMA_VERSION`) and renders
  the equity curve (+benchmark), metrics, fills, and guardrail actions two ways: a
  pure-stdlib self-contained static HTML export (`--static`, zero external refs) and a
  thin, lazily-imported FastAPI server (`--serve`). FastAPI/uvicorn are the optional
  `dashboard` extra (locked additively into `uv.lock`; mypy override), so the fast gate
  stays green without them. CLI: `--interval 1d|1h|30m|5m|1m` on backtest/paper/sweep;
  backtest & paper now emit `result.json`; new `trading dashboard --static|--serve`.
  Fast gate green; the full daily→intraday→result.json→dashboard pipeline verified end
  to end offline on synthetic data.
- **Curated universes (offline-verified):** `universe.py` (ADR-0024) holds named
  stock baskets — a frozen `Basket` + `BASKETS` registry with `get_universe` /
  `get_sector_map`, seeded by `blue20` (20 mega-cap US names across 8 sectors). The
  CLI expands a `@name` sigil on `--symbols` (unknown -> exit 2 naming the baskets)
  and `--sector-map` (unknown -> the ValueError CLI-error path); plain comma lists
  are unchanged. Fast gate green; `backtest --source synthetic --symbols @blue20
  --sector-map @blue20 --max-sector-exposure 0.30` runs end to end offline. The two
  honesty caveats in the module docstring are now both *addressed* rather than merely
  stated — see the validation batch below.
- **Cross-sectional strategy (offline-verified):** `cross_sectional`
  (`strategies/cross_sectional.py`, ADR-0025) joins the registry — the first
  *cross-equity* (relative-strength) strategy. Each rebalance it ranks the whole
  universe by trailing total return over `lookback` (default 120) from
  `context.history` (past+present only), holds the top `top_k` (default 8) at equal
  weight `weight/top_k` (weight default 0.9), and targets 0.0 for the rest (exit).
  Turnover is controlled by a `rebalance_days` cadence (default 21 ≈ monthly), not
  daily churn; long-or-flat only; warmup stays flat until `lookback` bars exist. All
  four params sweep via `trading sweep --param` (constructor kwargs). Fits the
  existing `Strategy` seam with no engine/interface change; `weight/top_k` must stay
  under the position cap (K=8 → ~11%, safe) or the guardrails clamp. Fast gate green;
  runs end to end on `--symbols @blue20 --source synthetic`.
- **Validation-honesty batch (three lanes, offline-verified):** the checks that decide
  whether a reported number means anything.
  **True walk-forward** (`sweep.run_walk_forward`, ADR-0026) — `--folds N` cuts the
  range into folds, tunes the whole grid **in-sample**, then runs the single winner
  **exactly once out-of-sample**; the summary leads with mean OOS Sharpe and the
  IS→OOS degradation. The pre-existing `--windows` is a *plain* per-window grid sweep
  (all in-sample) and is unchanged; passing both is an error. A spy adapter proves the
  OOS span is requested exactly once, and a rigged fixture proves the summary reports
  the IS winner's *worse* OOS numbers rather than the best OOS combo.
  **Broker-verified universe** (`universe.validate_universe` + `AlpacaClient.get_asset`,
  ADR-0028) — sorts a candidate basket into `usable` (tradable **and** fractionable),
  `unusable` (the broker said no), and `unverified` (the lookup failed — unknown, not
  rejected); nothing is filtered silently. CLI: `trading verify-universe --symbols
  @blue20` (needs creds + `alpaca-py`; exits 1 when not clean). `universe.py` still has
  **no runtime import** of `trading.data` — the client is typed structurally, enforced
  by a subprocess test.
  **Survivorship bias** (ADR-0027) — recorded as an accepted, documented, *unfixed*
  limitation: `blue20` is today's winners, yfinance has no delisted names, so curated
  backtests are an **upper bound**; forward paper results are survivorship-free and
  should outweigh them.
  **Liquidity + significance** (`liquidity.py`, `metrics.entry_count`,
  `strategies.free_parameter_count`, ADR-0029) — `--min-adv` screens the universe by
  average dollar volume measured in a formation window ending **before** `--from`
  (computing ADV over the backtest range would be look-ahead; a test records every
  range requested from the adapter and asserts each ends before the start line). Every
  run now reports its entry count, and below 30 trades per free parameter the summary
  warns explicitly. `volume` was parsed by every adapter and read by nothing until now.
- **Halt recovery (offline-verified):** the drawdown kill switch can **re-arm**
  instead of latching for the whole run (ADR-0031) — the latch was measured to halt
  every strategy in ~2001 on 2000-2020 real data and then block entries for 19 years
  (`cross_sectional`: -3.91% latched vs +1727% neutralized). Two opt-in `RiskConfig`
  knobs, `halt_recovery_drawdown_pct` and `halt_cooldown_bars` (CLI
  `--halt-recovery-drawdown` / `--halt-cooldown-bars` on backtest/paper/sweep), both
  `None` by default so prior runs are byte-identical. Whichever triggers **first**
  re-arms (OR, not AND: a halted long-or-flat book drains to cash and freezes its
  drawdown, so AND measurably reinstated the permanent latch). Anti-flap is enforced:
  the config rejects a recovery threshold at/above `max_drawdown_pct`, re-arming
  resets the drawdown *control* peak to the resume equity (reported drawdown still
  comes from `metrics`), and a re-arm bar never re-halts — so with a cooldown of N,
  halts cannot recur faster than every N+1 bars. `BacktestResult` keeps
  `halted`/`halt_ts`/`halt_reason` (first halt) and adds `halt_episodes`
  (`(halt_ts, reason, resume_ts)`); `result.json`'s `halt` gains `episode_count` +
  `episodes` additively, so `RESULT_SCHEMA_VERSION` stays **1**. Fast gate green.
- **Alpaca live verification — the paper path actually runs now (2026-08-04):** the
  whole Alpaca path had been merged **without ever being executed** (ADR-0018:
  "verified by inspection and types only"). It has now been driven against a real
  paper account. `alpaca-py` is locked as the optional **`alpaca` extra**
  (`uv sync --extra alpaca`; ADR-0018 amended) — and installing it immediately
  exposed **8 `mypy --strict` errors**, because CI's `typecheck` job runs
  `uv sync --frozen` (no extras) so the SDK was typed as `Any`: every client method
  returns `Model | Dict[str, Any]` (`_require_model` narrows it, failing loudly on
  the raw-dict arm) and `TradeAccount.cash`/`.equity` are `Optional[str]`
  (`_require_float` names the field instead of crashing in `float(None)`). CI now
  type-checks **twice**, the second time with the extra installed. Three real bugs
  followed, each a failing test then a fix: **(1)** only 2 of Alpaca's 5 terminal
  order statuses were recognised, so a `canceled`/`expired`/`replaced` order leaked
  into `_pending` forever and burned the full 30s poll timeout every bar
  (`TERMINAL_STATUSES`, public `pending_order_ids`, partial fills still emitted —
  ADR-0033); **(2)** `paper --broker alpaca --live` could not fetch one bar — the
  live feed polls to `now` and a free data plan answers **HTTP 403** on the SIP tape
  inside ~15 min, so the feed is now a client construction property with
  `--data-feed` (live Alpaca defaults to `iex`) and a plan refusal is a classified
  `DataSubscriptionError`, not a raw traceback (ADR-0034); **(3)** `--live` sessions
  lost their artifacts, since Ctrl-C is the only exit and it skipped past the
  equity CSV / `result.json` / summary (`PaperSession.finalize` + a CLI
  `KeyboardInterrupt` path — ADR-0033). Verified live: account/positions,
  `get_asset` (the 404→`LookupError` branch really fires; the `AssetExchange.`
  prefix really needs stripping), daily + 1h bars, raw-vs-adjusted across AAPL's
  4:1 split (499.30 raw vs 121.08 adjusted), a real fractional fill through
  `AlpacaBroker`, and a 377-bar live paper session. **Both curated baskets came back
  100% clean** — `blue20` 20/20, `core10` 10/10 tradable+fractionable (ADR-0024/0028
  amended; it is a snapshot against one account, not a permanent fact). 23 new
  integration tests, double-gated on creds **and** SDK, skip cleanly in CI.
- **A run keeps its information (2026-08-08, offline-verified):** two lanes closing
  gaps ADR-0032 had recorded against itself. **Paper feed per-symbol guard**
  (`data/recent_window.py`, ADR-0035) — `RecentWindowFeed.poll` used to fetch in an
  unguarded loop, so one bad ticker killed a whole paper poll; it now guards each
  symbol exactly the way `load_series` does, reusing `AbsentSymbol` and the same two
  reason codes rather than re-declaring them. The asymmetry is the point: a dead
  backtest is re-runnable, a dead **live session is gone** (it is the one
  survivorship-free evidence this bench has, ADR-0027), and a session polls the same
  symbol hundreds of times so a transient failure is a certainty, not an edge case.
  A symbol is **never quarantined** — every poll retries every requested symbol, so
  the traded universe cannot silently shrink mid-session; persistence changes the
  *loudness* only (`absence_streaks`, `persistently_absent` at 3 consecutive misses,
  log escalating WARNING→ERROR on state change, INFO on recovery). A still-forming
  bar is not an absence, and a poll where everything fails returns an empty feed
  rather than raising — the existing `max_empty_polls` still stops a real outage
  cleanly, with artifacts finalized. **Absent symbols and benchmarks are reported**
  (`report.py`, `cli.py`) — `summarize` prints a `Traded:` line plus a per-symbol
  `⚠ … contributed no bars` caveat *directly under* `Symbols:`, because a shrunk
  universe is a caveat on every figure below it rather than an event like a clamp;
  `result_to_dict` gains a top-level `absent` list, additive, so
  `RESULT_SCHEMA_VERSION` stays **1**. And a failing `--benchmark` symbol now costs
  one warning line instead of the whole command: `cli._run_benchmark` catches
  `EmptyUniverseError` only — after ADR-0032 every way the benchmark's *data* can
  fail arrives as that one type, while a broken guardrail or sizing crash still
  propagates, because that would make the strategy numbers suspect too. Still open
  from ADR-0035: `trading paper` does not yet surface `feed.absent` /
  `persistently_absent` in the session summary or `result.json` — a dropped symbol
  reaches the operator through the log record only.
- **Market-closed order branch verified live (2026-08-08, ADR-0036):** the one path
  PR #34 could not execute. With the venue shut, a fractional `TimeInForce.DAY`
  market order is **parked at status `accepted`** — not filled, not rejected — which
  is correctly non-terminal, so the poll times out cleanly and the id stays in
  `pending_order_ids`; cancelling moves it to `canceled` in under a second and the
  next `on_bar` settles it on the first poll and evicts it. Two real defects fell out.
  **(1)** `AlpacaBroker.rejections` recorded `(order_id, reason)` while
  `SimulatedBroker`, `BacktestResult.rejections`, and `report.result_to_dict` all use
  `(Order, reason)` — `Engine._finalize` merges them through a `getattr`, so
  `mypy --strict` never saw it, and the first order to end `canceled`/`expired`/
  `replaced` in a live session crashed `result.json` with `'str' object has no
  attribute 'symbol'`. An unfilled DAY order **expires** at the close, so that is the
  routine end of every order this branch parks. Fixed to `(Order, reason)`, pinned
  three ways in the fast layer (including a shape-match against `SimulatedBroker`).
  **(2)** the seam had no way to take a parked order back, so the live test's cleanup
  left a queued buy that would fill at the next open — `AlpacaClient.cancel_order` is
  now the seam's sixth call (the widening ADR-0017 anticipated), idempotent on an
  already-terminal order and `LookupError` on an unknown id, both observed against the
  venue rather than assumed. 5 new live tests (skip when the market is open) + 8 fast.
  Account left flat. Still open: an order that *expires* overnight (same code path as
  `canceled`, not yet watched). Duplicate order stacking, the other gap this ADR
  recorded, is now closed — see below.
- **A parked order cannot be duplicated (2026-08-08, ADR-0036 amended, offline-verified):**
  while an order sat `accepted` at the venue the portfolio reconciled from a flat
  account, so a target-weight strategy re-emitted the same order every bar and
  `AlpacaBroker` submitted it again — orders compounding for as long as the venue held
  them, then all filling at the open. And the guardrails were **no backstop**:
  `Guardrails` nets same-bar committed exposure, but that tally resets at the top of
  every bar while `current_gross` reads off a book a parked order leaves flat, so each
  bar re-authorised a fresh *full* gross allowance. Measured: five bars of an unmet 20%
  target queued **100% of equity**. `submit` now **refuses** a new order when the broker
  is already working one in the same symbol **and side**, recording `(Order, reason)` on
  `rejections` (so it reaches `result.json` and the summary, never a silent drop) and
  naming the working order's venue id. Keying on the side is what makes "never block an
  exit" structural rather than a special case: long-or-flat means a SELL is the only way
  out (ADR-0011), the same asymmetry the halt path already encodes (ADR-0013/0031), and
  an exit is never even compared against a working entry. A duplicate SELL *is*
  suppressed — the first is already working and will still fill; a second would oversell.
  Partial fills stay legitimate (ADR-0033): the key is *working*, not submitted, so a
  partially-filled-then-`canceled`/`expired` order is out of the pending set and a
  follow-up for the remainder goes through, while one still reporting
  `partially_filled` suppresses the remainder until the venue settles it. Built from the
  state the broker already had (`_pending` + `_requested`) — no new bookkeeping, no seam
  change, and `SimulatedBroker` fills within the bar so it has no working order to
  duplicate: **the backtest path is untouched**. 10 new fast tests, including the
  exposure statement asserted end to end through the real `Engine` with default
  guardrails so the cross-bar hole cannot reopen quietly. This is the **symptom-level**
  guard; the intent-level fix (the sizer netting in-flight quantity, so the duplicate is
  never generated) is deliberately deferred as **KAN-678** — defence in depth, not
  alternatives. Known cosmetic gaps, both in the shared engine's per-bar bookkeeping
  rather than the broker: a refusal reaches `BacktestResult.rejections` but not that
  bar's `BarOutcome.broker_rejections` (the engine snapshots the broker's list around
  `on_bar` only) and the refused order still appears in `BarOutcome.submitted`.
  ~~The live test is unexecuted~~ — **now run, see below.**
- **The duplicate guard, witnessed live — and the venue refuses things too
  (2026-08-08, ADR-0041):** the one half of ADR-0036 that shipped unexecuted was
  driven against the paper account with the venue shut. **The guard holds exactly as
  designed:** three bars of the same unmet `BUY 0.01 AAPL` queued **one** order at the
  venue (parked `accepted`) plus two refusals naming its id, confirmed against
  Alpaca's own order list; the whole pre-existing market-closed class still passes, so
  the guard did not disturb the parked-order path. Two things the offline fake had
  wrong. **(1)** the venue is genuinely no backstop — two identical BUYs submitted
  straight at the client both came back `accepted` with distinct ids, both working, so
  ADR-0036's *reasoned* premise is now checked (and has its own live test, so the day
  Alpaca starts deduplicating we hear about it). **(2)** the venue **refuses the
  opposite side** while an order is working: `403 {"code":40310000,"message":"potential
  wash trade detected. use complex orders","reject_reason":"opposite side market/stop
  order exists"}`. Nothing caught it, so the raw SDK `APIError` travelled out of
  `RealAlpacaClient.submit_order`, out of `AlpacaBroker.submit`, through
  `Engine._step` and out of `PaperSession.run` — the same artifact loss ADR-0033 fixed
  for Ctrl-C, through a different door, on the *routine* path (the refusal only
  happens while an order is parked, i.e. every overnight and weekend session), and a
  breach of ADR-0017's "no SDK type escapes the seam". Now classified:
  `OrderRejectedError` + `_classify_order_error`, discriminating on **Alpaca's own
  error taxonomy** rather than a message substring — every refusal of a specific order
  carries an eight-digit numeric `code` (403/`40310000` wash trade & insufficient
  buying power, 422/`42210000` unknown asset & fractional short) while a bad key
  answers `401 {"message": "unauthorized."}` with **no code**, so a 4xx-that-is-not-
  401/429-with-a-code is a refusal and everything else propagates (ADR-0028's "the
  broker said no" vs "we could not ask", biased toward propagating: a run that cannot
  trade must stop, not narrate). `AlpacaBroker.submit` records it as `(Order, reason)`
  carrying the venue's words verbatim, nothing enters `_pending`, and the next bar may
  retry. `FakeAlpacaClient` gains side-scoped `set_submit_refusal` /
  `set_submit_failure` — a fake that could never say no is exactly why the live test
  asserted an exit the venue refuses. **ADR-0036's "a working BUY can never block a
  SELL" is narrowed**: true of our guard (side-keyed, structural), false of the system
  — a parked entry blocks the exit at the venue until it settles, which costs nothing
  while the venue is shut but is real intraday, and is one more argument for KAN-678.
  16 new fast tests + 5 live (double-gated, skip when the market is open). Account left
  flat and checked: no positions, no working orders, $100,000.06.
  **Separately:** an adjusted AAPL series came back carrying its 4:1 split. Recorded
  here at the time as "Alpaca has stopped applying split adjustments" — **that
  diagnosis was wrong in mechanism**, and ADR-0045 corrects it: the defect is one
  symbol's data, not the provider's pipeline. See the split-guard bullet below.
- **Fill divergence — is the modelled 5 bps real? (offline-verified, ADR-0038):**
  `divergence.py` answers the one question no backtest can. `ShadowBroker` is a
  **`Broker` decorator** (no engine change, no `if paper:` — ADR-0002 intact) that
  forwards `portfolio`/`submit`/`on_bar`/`rejections` to the live broker verbatim and
  replays the same orders through a throwaway `SimulatedBroker` seeded from a *copy*
  of the pre-bar live book. The counterfactual is deliberate: the reference price is
  the **next bar's open** — exactly what `SimulatedBroker` fills at — so both the
  realized and the modelled fill divide by the *same* reference and `realized −
  modelled` is a statement about the cost model, not about which bar was picked. The
  reference is captured once and never re-anchored if the venue settles bars later.
  Price notion follows the feed and is printed (`--live` is RAW per ADR-0021; the
  `--once` replay materializes adjusted bars and says so) — a raw fill measured
  against an adjusted open is meaningless arithmetic that still prints a number.
  Latency is *observation* latency off the injected `Clock` (never `time.time()`), an
  upper bound because a polling broker only notices a fill when it polls. Nothing is
  dropped: a venue rejection vs a modelled fill, a modelled funding rejection vs a
  venue fill, a partial fill (ADR-0033) as one `partial` row, and an order still
  parked at the venue (ADR-0036) as `pending` are all rows. **The shadow cannot
  perturb the live path, structurally:** the live call runs first and unguarded, all
  shadow work is inside `try/except Exception` that disables the shadow and records
  the failure, and the counterfactual holds a copy with no client. Proved by running
  the same strategy through a plain broker and through a `ShadowBroker` whose shadow
  raises on every call and asserting the two `BacktestResult`s are **equal**; the null
  test (simulated vs its own model → exactly zero divergence) calibrates the
  reference price. CLI `trading paper --divergence` writes `fill_divergence.csv` and
  prints the block; **off by default**, with a CLI test asserting `equity_curve.csv`
  and `result.json` are byte-identical with and without the flag. Below
  `MIN_PAIRED_FILLS = 30` the verdict says the model is "neither confirmed nor
  refuted" (ADR-0029's spirit). **Run live against the paper account (2026-08-08,
  venue shut):** `AAPL buy 0.01 — live pending | model filled @ 311.5507` off a raw
  open of `311.395`, i.e. exactly 5.00 bps, with the parked-order case (ADR-0036) as
  the reported divergence and the verdict correctly refusing to conclude anything;
  account left flat and checked. Still unverified: a *filled* live order (needs the
  venue open — covered offline, and the live test asserts it when the market is
  open), so there are **zero real paired fills** behind the 5 bps question so far.
  Wanted next: a `divergence` block in `result.json` + a dashboard panel (additive;
  `divergence_rows` already emits the flat shape).
- **Is the Sharpe a measurement or a point estimate? (2026-08-08, ADR-0039):** every
  headline figure the bench printed — Sharpe, Sortino, Calmar, alpha — was a point
  estimate rendered to two decimals, a format that reads as a measurement. `metrics.py`
  now qualifies it three ways. **A stationary block bootstrap** (`sharpe_confidence_interval`,
  Politis & Romano: geometric block lengths, default 60 bars) brackets the Sharpe with a
  percentile interval; resampling *individual* returns instead would destroy the serial
  structure a trend edge consists of and hand back a **narrower**, more confident answer
  from less information (measured on the AR(1) fixture: width 2.975 with 60-bar blocks vs
  1.966 i.i.d. — the inequality is pinned by a test). **A paired win rate**
  (`paired_bootstrap`) answers "beats the benchmark in X% of resamples" by drawing **one**
  index sequence per resample and applying it to *both* series — resampling them
  independently compares the strategy in one imaginary market against the benchmark in a
  different one, and the guard fixture (strategy = benchmark + a constant, so its Sharpe is
  higher *by construction*) drops from 1.0 to 0.585 the moment you do. **Trial deflation**
  (`SweepSummary.trial_count` / `deflated_winner()`, Bailey & López de Prado's
  `expected_max_sharpe` + `probabilistic_sharpe_ratio`) scores a search's winner against
  the Sharpe the luckiest of N skill-free trials would have shown — and the correction
  bites through the candidates' *spread*, not merely their count. Honesty rails throughout:
  below `MIN_BOOTSTRAP_OBSERVATIONS = 30` return periods there is **no** interval and a note
  saying why; a short series gets its block length cut and the reduction is printed, not
  hidden; an interval straddling zero says in words that the sample cannot distinguish the
  strategy from having no edge; and the trial count **always** prints the caveat that it
  covers one invocation and is a **LOWER BOUND** (`metrics.trial_count_note`, shared by the
  backtest and sweep paths so the sentence cannot drift). Determinism is part of the API:
  every entry point takes an explicit `seed` (`DEFAULT_BOOTSTRAP_SEED = 20260808`), builds
  its own `random.Random`, never touches the module-global RNG, and prints the seed.
  **Wired to the CLI (KAN-675):** `backtest --bootstrap` (plus `--bootstrap-resamples` /
  `--bootstrap-seed`) computes the block **once** and hands it to both `summarize` and
  `write_result_json`; it is **off by default** because the 1,000-resample default costs
  ~2.7 s on a 21-year daily run, and neither `summarize` nor `result_to_dict` ever derives
  it internally — writing a `result.json` must not silently pay for a bootstrap nobody
  asked for. Without the flag the summary and `result.json` are byte-identical to before
  (pinned by a literal golden in `test_report.py` and a CLI-level identity test).
  `sweep` needs no flag: it already ran every trial and kept each one's `ReturnMoments`, so
  the winner's deflation is free arithmetic and prints under the ranking table always.
  `result.json` gains one additive top-level `significance` key (null when not requested),
  so `RESULT_SCHEMA_VERSION` stays **1**.
- **CI's merge path no longer leaves the machine (2026-08-08, ADR-0040):** the
  required `integration` job made live yfinance calls, so on 2026-08-08 an upstream
  `YFRateLimitError` while landing PR #40 blocked a merge that had nothing to do with
  the code — and a rate limit is likeliest exactly when the repo is busiest, since
  every PR run spends more request budget. The job is now **entirely offline** and a
  second job, `integration-network` (`pytest -m network`, nightly `schedule` +
  `workflow_dispatch`, **never on `pull_request`, never a required check**), holds the
  one test that is live by definition: the provider-contract check that yfinance still
  returns the OHLCV columns the adapter parses. The boundary is a **marker**, not a
  path — `network` layers tests by *what they can block*, and the fast gate deselects
  it too. The ADR-0008 phantom-split guard runs off a committed 12 KB cache CSV
  (`tests/fixtures/yfinance_cache/AAPL_20200601_20201201_adj.csv`; 2020-06..2020-12 is
  five years past and immutable) with a stub fetcher that **raises if called**, so a
  missing fixture cannot silently fall back to the network. Two worse problems fell
  out. **(1)** ADR-0032's premise was wrong: `yf.download` catches *every* per-ticker
  exception and returns an empty frame, so a 429 reached the engine as
  `REASON_NO_BARS` — `EmptyUniverseError: … not listed in this window` — meaning a
  provider refusal read as a data regression and, worse, a real break read as a flake
  to re-run. `_default_fetch` now probes an empty response through `Ticker.history`
  (which re-raises `YFRateLimitError` unconditionally while a genuine absence stays
  empty) and raises `ProviderRefusedError` → `REASON_FETCH_FAILED`; classification is
  by **exception type**, never by matching log text. **(2)** the split guard never
  discriminated: with the default `max_position_pct = 0.25` an *unadjusted* series
  bottoms out at −25.3%, inside the −35% floor it asserts, so the test passed on raw
  prices. It now runs fully invested (−8.0% adjusted vs −73.9% unadjusted) and a
  sibling test de-adjusts the same fixture by the known 4:1 ratio to prove the floor
  trips. Verified in a network namespace with connectivity removed: the required layer
  passes, the `network` layer fails.
- **The benchmark stops sitting in cash (2026-08-08, ADR-0037 amended, KAN-672):**
  `--benchmark` runs `buy_and_hold` unconstrained, and `buy_and_hold` sized its one
  allocation from bar *t*'s close while the fill lands at bar *t+1*'s open plus 5 bps
  (ADR-0001/0004). An overnight gap up beyond the ~20 bps of `INVESTED_WEIGHT` headroom
  overshot the cash, the broker rejected — **recorded, not raised**, so
  `_run_benchmark`'s `except EmptyUniverseError` could not see it — and the strategy had
  already latched `_invested`, so **one unlucky bar left the benchmark 100% in cash for
  the whole run**, printed as a confident `Benchmark (SPY): +0.00%`. Measured: **22 of
  50** synthetic seeds over 2018. Newly urgent because ADR-0039's paired bootstrap reads
  that curve, silently turning "beats buy-and-hold" into "beats cash". The defect was the
  *one-shot entry*, not the arithmetic: the strategy now freezes the universe and weights
  on the first bar exactly as before but keeps the entry intent alive until the position
  exists, latching only then. A held leg is never re-targeted, so it stays buy-and-hold
  rather than becoming constant-mix, and **the first bar is byte-identical** (on a flat
  book equity *is* the cash, so the same `TargetWeight`s go out) — the entire fast suite
  passed unmodified. One wrinkle: on a *partly* established book, re-asserting a weight
  of equity demands cash the filled legs already spent, which measured **260 rejections
  in one 5-symbol run** and still never established the last leg; a retry there is
  therefore funded from the cash that actually remains, with the same headroom constant,
  and rounds to zero — submitting nothing — when the cash is gone. Worst case across the
  same 50 seeds: 5 rejections, every leg held. **22/50 flat → 0/50**, worst entry delay 7
  bars of 261. Separately and *independently of that fix*, `summarize` now prints a
  caveat under the `Benchmark (…)` line when the benchmark's peak exposure is zero ("the
  return on idle cash, not a market return") or when it held nothing until later than the
  first fillable bar, quoting the benchmark's own first rejection — which `summarize` had
  never looked at, counting only the strategy's — and `cli._run_benchmark` warns on
  stderr for the zero-exposure case. That guard is tested against a hand-built flat
  benchmark so it cannot go quiet as the strategy improves. `RESULT_SCHEMA_VERSION` stays
  **1** (nothing added). Known gap: nothing caps *how late* a benchmark may enter — the
  summary names the bar and leaves the judgement to the reader.
- **A live session stopped trading a week of history on its first poll (2026-08-08,
  ADR-0042, KAN-697):** `RecentWindowFeed.poll` asks for `[datetime.min, now]` and
  keeps the newest `DEFAULT_PAPER_LOOKBACK = 512` completed bars, and
  `PaperSession.run` treated every unseen timestamp as *fresh* — so on the **first**
  poll of a `--live` session all 512 backfill bars went through `Engine._step`, which
  runs the strategy, sizes, and **submits real orders**. Measured on the real live
  wiring simulated offline (`RecentWindowFeed` + `interval_is_complete` +
  `PaperSession` + a `FakeClock` that advances on `sleep_until`), `--interval 5m`,
  session opening 15:02: **58 orders on bars that had closed before the session
  started vs 5 on live bars**, the first one stamped eight days earlier. That poisons
  the one thing paper trading is for — a backfill order's reference price is a
  historical open while the venue fills today, so the ADR-0038 divergence sample was
  ~86% noise and still cleared `MIN_PAIRED_FILLS` to print a verdict. The two obvious
  fixes are both worse. **Skipping** the backfill starves the strategy: history
  accumulates *only* inside `_step`, so `sma_crossover` would need 20 live bars
  (100 min at 5m) and `cross_sectional` 121 before it could act. **Replaying with
  submission suppressed** desynchronizes it: strategies are transition-driven
  (`_long: dict[str, bool]`), so one fed history with its orders swallowed believes it
  is long against a flat book, sees no transition on the live bar, and sits flat all
  day *silently*. What ships instead: `engine.prime_history` loads warmup bars as
  **data** — history + `last_close`, with the strategy, sizer, guardrails and broker
  never invoked and **no `EquityPoint`** (the account held nothing then; a fabricated
  curve corrupts every metric). The boundary is the **first poll that reveals bars**,
  not "the first poll" (an opening fetch failure returns an empty feed under ADR-0035,
  which would just delay the bug one poll) and not a wall-clock cutoff (a bar
  mid-formation at startup is stamped *before* startup and would be skipped as
  warmup); a priming poll resets the empty-poll counter, and a bar arriving
  mid-session is never warmup. `PaperSession(warmup=True)` is the **default** — the
  safe one — and `trading paper --once` passes `warmup=live`, i.e. opts out, because
  replaying `[from, to]` and trading it *is* that mode. `--once` is byte-identical,
  proved not argued: same artifacts and stdout before/after, with the equity CSV's
  SHA-256 pinned as a golden; `Engine.run` is untouched and a backtest diffs clean
  against `origin/main`. The warmup is never silent — `warmup_bars` / `warmup_span` /
  `warmup_complete` on the session, plus a `run(on_warmup=...)` hook so the CLI's one
  line reaches stdout *and* `paper_session.log` the instant priming finishes — the
  session then sleeps to the next boundary, so announcing on the first live bar would
  leave a 1h session silent for an hour, indistinguishable from a hang. New
  `paper --lookback N` exposes the
  window (a **floor** under `--once`, so it can never truncate a replay).
  `RESULT_SCHEMA_VERSION` stays **1**. Known gaps: the warmup is not in `result.json`
  or the dashboard, and nothing checks the primed history is actually long enough for
  the configured strategy's lookback.
- **Pre-Monday hardening batch (2026-08-09, seven ADRs, six PRs):** everything below
  landed in one day to make the 2026-08-10 live divergence run survivable
  (`docs/monday-divergence-run.md`). Two of the seven were found *while verifying
  something else*, and both would have silently ruined the run.
- **A refusal reaches the bar it happened on (ADR-0044, KAN-679):** `Engine._step`
  diffed `broker.rejections` around `on_bar` **only**, so a refusal recorded at
  *settlement* reached that bar's `BarOutcome.broker_rejections` while one recorded at
  *submit* did not — which is exactly the duplicate-order guard (ADR-0036) and the
  venue's own veto (ADR-0041). Nothing was lost from the end-of-run artifacts
  (`_finalize` merges the broker's whole list), which is why it was called cosmetic —
  but **a `--live` session has no summary until it ends**, its per-bar status line is
  the operator's only real-time signal, and `cli._format_bar` has rendered
  `broker_rejections` since paper mode shipped. The field existed, the renderer
  existed, the engine never filled it in. Second gap, same fix: a refused order was
  still appended to `BarOutcome.submitted`, asserting that an order the venue never
  received had been placed. `_step` now diffs the rejection list around each `submit`
  too, **per order**, so a bar with one refusal and two acceptances reports exactly
  that, recording `checked` (never `order`) for the ones that got through. Reporting
  only — `_finalize` still merges the broker's list once. The backtest is untouched
  *structurally*, not merely by measurement: `SimulatedBroker.submit` only queues and
  has no rejection path, and `Engine.run` discards the `BarOutcome`. **`cli.py` needed
  no change.** 12 new fast tests; reverting the fix turns exactly 7 red.
- **A stopped session still writes its artifacts, and says what it did (ADR-0043,
  KAN-681/682):** nothing in `src/trading/` handled a signal, so the only graceful exit
  was `except KeyboardInterrupt` — i.e. SIGINT. `docker stop`, `systemd stop`, a reboot
  and a plain `kill` all send **SIGTERM**, whose default disposition kills the
  interpreter without unwinding, so `PaperSession.finalize()` never ran — the loss
  ADR-0033 exists to prevent, arriving through the *deployment mechanism*. Reproduced
  and then re-verified independently: `rc=-15` with only `paper_session.log` before,
  `rc=0` with all three artifacts and finalize in **0.09 s** after (Docker's grace is
  10 s). A handler raises `SessionTerminated`, a **`KeyboardInterrupt` subclass**, so
  ADR-0033's except-path catches it unchanged — one exit route, two names for what
  triggered it. **Raising, not a cooperative flag:** a live session sits inside
  `Clock.sleep_until` for a whole bar interval (5 min on Monday, an hour at `1h`), so a
  flag would be read long after SIGKILL landed. **A signal arriving during finalization
  is dropped** — truncating the `result.json` the first signal was honoured to save is
  strictly worse than taking a moment longer; `kill -9` remains the hard exit. Exit
  code is **0**: a clean stop must not read as a crash to a supervisor (EPIC-86).
  Installed by `trading paper` only, restored on exit, never at import. Alongside it,
  **logging is configured once, by the CLI callback** (`logging_config.py`, global
  `--log-level` / `--log-format text|json`): records to **stderr** in UTC while stdout
  keeps the per-bar report untouched, and the level governs the `trading` logger while
  the root stays at WARNING — **quieting is global, verbosity is ours**. Before this the
  package had one logger (ADR-0035) and no configuration, so its escalation warnings
  were unstamped and its recovery INFO line was invisible. Proved with a **real SIGTERM
  to a real subprocess**, which found a genuine bug: `getLogger(__name__)` is
  `"__main__"` under `python -m trading.cli`, outside the tree `--log-level` sets, so
  every lifecycle record vanished in exactly the deployment shape being fixed. Known
  gaps: **SIGHUP is unhandled** (closing the terminal still kills the run — use
  `nohup`/`tmux`), and the engine/guardrails/broker have no loggers of their own.
- **A phantom split reaches the bench through Alpaca (ADR-0045, KAN-694):** Alpaca's
  `adjustment=all` serves AAPL's 2020-08-31 bars with the 4:1 split **not** backed out
  — a bare **-74%** day inside the *adjusted* series, ADR-0008's oldest invariant broken
  through `--source alpaca`. **The premise everyone started from was wrong:** it is
  **one symbol's data, not the pipeline**. Measured independently, same day, same
  account — AAPL 4:1 → factor **1.0000** (not applied) while TSLA 5:1 → 5.0003, NVDA
  4:1 → 4.0001, AMZN 20:1 → 20.0001, GOOGL 20:1 → 20.0001. **TSLA split on the same
  session as AAPL and is correct**, so it is neither provider-wide nor date-scoped. And
  **Alpaca disagrees with itself**: its corporate-actions endpoint reports the split. So
  detection is sound rather than heuristic, and a blanket refusal would have been a
  permanent repo-wide tax for one ticker that sits in `blue20`. Every **adjusted** fetch
  is now cross-checked: `applied = (raw[pre]/adj[pre]) / (raw[post]/adj[post])` — the
  split ratio if applied, **1.0** if not, with the stock's own move **cancelling
  exactly**, so a ±30% ex-date gives the same answer. A failure raises classified
  `UnadjustedSplitError`, per symbol **and** per window, self-healing the day the
  provider is fixed. **RAW is never verified and costs no extra request** — an
  unapplied split is what raw *means* (ADR-0021) — which is why `paper --live` is
  untouched, confirmed by fetching AAPL across the split window raw: **bars returned, no
  raise, zero corporate-actions calls**. "We could not ask" (lookup failure) warns and
  passes bars through (ADR-0028's third bucket). Escape hatch is
  `AlpacaAdapter(verify_adjustments=False)`, a constructor param not a CLI flag. Seam
  gains a 7th call, `get_splits` → our own `SplitEvent`. A backtest routes the refusal
  through ADR-0032's guard into a loud caveat + `result.json`'s `absent`;
  **`paper --once --source alpaca` is affected and fails as a raw traceback** (that
  branch fetches unguarded — pre-existing, `cli.py`'s to fix). The two red `TestRealBars`
  assertions are **not weakened**, just retargeted at TSLA's working split; the AAPL
  state moved to a strict nightly `xfail`. Applying adjustments ourselves is feasible
  (the endpoint has the rates) and deliberately **not built**. Not yet reported upstream.
- **Alpaca is watched nightly, and CI holds its first live credentials (ADR-0046,
  KAN-695):** ADR-0040 built the contract mechanism and pointed it at one provider; its
  own closing line said Alpaca was uncovered. KAN-694 proved that real — the split
  adjustment vanished and **nothing noticed**, because every Alpaca test sat behind a
  credentials gate CI could never satisfy, so "skipped" and "passing" were
  indistinguishable. `tests/integration/test_alpaca_contract.py` (marked `integration`
  **and** `network`, so the required job never runs it) asserts adjusted-means-adjusted
  on a **working** split, the AAPL defect as a **strict `xfail`** that turns the nightly
  **RED the day Alpaca fixes it**, the corporate-actions endpoint ADR-0045 depends on,
  and bar shape + `get_asset`. Absent secrets skip cleanly and emit a `::warning` saying
  a green job means nothing. **Secrets are not yet added** — `ALPACA_API_KEY` /
  `ALPACA_SECRET_KEY`, **paper only**; the whole layer is read-only. **Never add
  `integration-network` to branch protection.**
- **The live feed asked for a window no provider would answer (ADR-0047, KAN-714) —
  THE Monday blocker:** `RecentWindowFeed.poll` asked for `[datetime.min, now]` — year 1
  to now — on the reasoning that a wide net cannot miss anything. **Alpaca answers that
  with an empty response**, not an error, so every symbol read absent, ADR-0035 recorded
  a legitimate-looking `REASON_NO_BARS`, and a `--live` session stopped on
  `max_empty_polls` having primed nothing and submitted nothing, while printing absence
  warnings that read as a venue outage rather than as our own request. Measured live
  (AAPL, IEX, raw): `datetime.min` → **0** bars at 1d and 5m, `1900-01-01` → 1,516 /
  121,662, `now-5d` → 4 / 348 — so **not** a data-plan limit, and **not a regression**:
  `_FAR_PAST = datetime.min` dates to V5 (PR #6) and only ever bit through Alpaca. Every
  offline test was green because `SyntheticAdapter` **clips** a `datetime.min` start to
  its 1990 epoch (ADR-0030 documents the clipping as deliberate) and `FakeAdapter`
  filters any range — **the stand-ins were more forgiving than the provider**, so a
  regression test written against them passes whether or not this is fixed (ADR-0040's
  lesson, second sighting). The same request made a 1-minute synthetic poll fabricate
  **3.7 M bars per symbol** (158.6 s → 0.1 s). `poll` now asks a bounded window sized by
  `fetch_span`, which pays two conversions — the 6.5 h session inside the 24 h day (a 5m
  bar is one of ~78/day, not 288) then `365/252` calendar days per session — and then
  `WINDOW_SLACK = 4`, so a source must be a **quarter** as dense as a market calendar
  before truncating the ADR-0042 warmup. The interval reaches the feed through the
  completeness policy that already carried it; an unstated policy gets the **widest**
  window (erring wide costs a fetch, erring narrow costs history). **A universe-wide
  clean-but-empty answer is now loud** — one ERROR naming the window asked for; twenty
  mega-caps do not delist on the same poll, and that silence is what hid this.
  Per-symbol absence is untouched. Verified live on the real Monday command with the
  venue shut: **`Warmup: primed 645 completed bar(s)`** where `main` said "no completed
  bars were available", no symbol absent, account left flat. `--once` byte-identical
  (four invocations hashed, including ADR-0042's golden); `cli.py` untouched. Known
  gap: nothing yet checks the primed history is long enough for the strategy's lookback
  (**KAN-702**) — this gives it a truthful number to check.
- **A crashed session keeps its measurement (ADR-0048, KAN-711):**
  `fill_divergence.csv` is the one artifact this bench produces that is **not**
  reconstructible — `paper_session.log` has the realized fills but no counterfactual, no
  reference price, no slippage — and every row lived in memory on the `ShadowBroker`
  until `finalize()`. ADR-0043 fixed the *signalled* half; it cannot reach `kill -9`, an
  OOM kill, power loss, or a suspending laptop (which the runbook warns about, there
  being no supervision). Reproduced with a real SIGKILL: the file was **absent
  entirely**; after, **227 rows on disk**. `DivergenceJournal` appends rows as they
  close, from `_flush_journal` at the end of `_observe` over what `_harvest` has just
  closed — and that placement **is** the late-settlement rule: a partial fill (ADR-0033)
  is amended inside attribution, before harvest, so the intermediate never hits disk; an
  order parked at the venue (ADR-0036) is not journaled at all and appears only if the
  session finalizes. A crashed file **under-reports; it never misreports**. It is a
  **byte prefix** of the finished file — independently confirmed, 177 surviving rows an
  exact prefix of 837 — so the survivor needs no tooling and is readable mid-session
  (what KAN-712 needs). `write_divergence_csv` and `_persist_state` now write a sibling
  temp file and `os.replace`. Journal I/O obeys ADR-0038's rule — after the live call,
  inside the same `try/except`, cursor advanced only on success — so a full disk
  disables the shadow rather than costing an order, proved by a journal that raises on
  every append producing an **equal** `BacktestResult`. A completed `--once` run is
  `diff -r` identical across all five artifacts. Cost: `fsync` ~1.6 ms per settling bar.
  Known gaps: `equity_curve.csv` is **not** incremental (deliberate — the session log
  already carries per-bar equity, its writer is shared with the backtest, and its rows
  gain a benchmark column at the end); the journal truncates the CSV at session *start*,
  so re-running into an occupied `--out` loses the old file earlier than before.
- **A live session tolerates silence in proportion to its interval (ADR-0049,
  KAN-671):** `PaperSession.run` stops after `max_empty_polls` consecutive polls
  revealing nothing new, the default is `2`, and `trading paper` overrode it only on the
  `--once` path — so the mode that runs for *weeks unattended* inherited a default
  written for a bounded offline replay, with no operator override. **A count is the
  wrong unit:** `2` polls is **ten minutes at `--interval 5m` and two days at `1d`**,
  which is why the card's two symptoms looked unrelated and were one bug. Measured on
  the real live wiring assembled offline: a 5m session hitting a **20-minute** gap at
  11:00 exited there with **17 live bars of a 77-bar day**, and a daily session started
  on a Thursday exited **Monday 00:00 UTC**. It exited *cleanly*; what was lost is the
  day. The tolerance is now a **duration** converted at the poll interval and floored in
  polls: `LIVE_SILENCE_TOLERANCE = 60 min`, `MIN_LIVE_EMPTY_POLLS = 4` (`1m → 60`,
  `5m → 12`, `30m/1h/1d → 4`). Tuned toward the **cheap error**: stopping late costs a
  dozen polls of a shut venue, stopping early costs the whole day. The floor was checked
  against the calendar rather than assumed — a normal weekend is **2** quiet daily polls
  and a three-day weekend **3**, so 4 clears both; four consecutive non-trading days
  would still end it, documented rather than handled. **The market calendar is
  deliberately not built** — that is KAN-687, it needs a new provider dependency, and a
  half-day it did not know about would end a session early, the exact failure being
  fixed. Chosen at `cli.py` where the live/replay distinction lives; the **diff to the
  shared `engine.py` is two hunks below `class Engine`** (a pure `silence_tolerance_polls`
  plus docstring), with no executable line inside `Engine`/`_step`/`Engine.run`/
  `_finalize`, and `Engine.run` has no empty-poll concept at all. New
  `paper --max-empty-polls N` overrides either path; a live session **announces its stop
  policy on startup** so an exit by policy is distinguishable from a hang. `--once`
  byte-identical (one disclosed exception: the ADR-0043 stderr lifecycle line gains a
  `max_empty_polls` field). `recent_window.py` untouched — an *empty poll* and an
  *absent symbol* are different conditions. **Monday's run now self-terminates about
  17:00–17:05 rather than 16:10–16:15, and is silent by design in between**; the runbook
  says so. Known gap: nothing tells the operator *why* it stopped.
- **The 5 bps assumption, measured at last (2026-08-10, ADR-0052):** the question the
  whole bench was built to answer. `sma_crossover` over `@blue20` at 5m ran live against
  the Alpaca paper account from 12:05 ET to the close — started 2h35m late and still
  cleared the bar: 53 bars, 63 orders, **60 paired fills** against `MIN_PAIRED_FILLS =
  30`. **Realized slippage 0.51 bps mean (median 0.59, stdev 3.75) against the model's
  5.00 — the cost model is conservative by ~4.5 bps**, with 54 of 60 fills better than
  modelled and both sides agreeing (buy +0.02, sell +1.20). So backtests have been
  **understating** returns, most for high-turnover strategies: the safe direction, and
  not a correctness bug. `slippage_bps` **stays at 5.0** on three grounds, all in the
  ADR: the measured mean is the same order as the IEX-vs-consolidated reference error
  (~0.4 bps on a mega-cap, ADR-0034), so the *level* is unresolved (95% interval −0.44
  to +1.46, though 5.00 sits 9.3 standard errors away, so "well below 5" is robust);
  **these are paper fills**, i.e. our cost model against *Alpaca's* fill model, since a
  paper account simulates rather than routes; and it is one afternoon, one venue, twenty
  mega-caps, ~$4,700 orders. KAN-618's sensitivity sweep is the honest next step, not a
  re-tuned constant. The run was clean — zero guardrail rejections, clamps, venue
  refusals, absent symbols, warnings or errors — and every weekend guard held: the
  bounded window primed 631 bars (ADR-0047), rows were durable as they settled
  (ADR-0048), the session self-terminated 60 min after the last bar (ADR-0049), and
  `make paper-live` survived a closed terminal (ADR-0051). Two things the run taught
  that no test had: the **parked-order case is persistent** — the session's NVDA sell
  was still working hours later, is the report's single outcome mismatch, and refused
  the flattening duplicate with the venue's own `held_for_orders` message through
  ADR-0041's classifier — and **a session ends holding its book plus any working
  orders**, so two stray BUYs would have rebuilt positions at the next open. Flattening
  is manual; the runbook now documents it. Known gaps the run exposed: no market
  calendar (KAN-687) let 6 extended-hours bars through `_step` (no orders on them, so
  the sample is clean — luck, not design), and a part-day run still prints
  `Sharpe 10.04` / `Annualized +35.25%` / `Turnover 107,106%` with nothing saying it is
  too short to annualize (KAN-705). (That annualization *caveat* is still unbuilt; the
  252-day calendar underneath it is fixed — see ADR-0054 below.)
- **Crypto groundwork — the equity assumptions baked into shared code (2026-08-11, three
  ADRs, three PRs, EPIC-87 phase 1):** deliberately landed **before** any crypto adapter
  exists, because the failure they prevent is silent: a first crypto backtest would
  annualize a 365-day market on a 252-day calendar under equity-tuned risk caps and print
  a confident number. All three are **library seams only — nothing is wired to the CLI**
  (`cli.py` and `engine.py` are untouched by all three), so a crypto run built through
  today's CLI still gets every equity default; the selection surface is one integration PR
  still to come. The whole batch is byte-identical to `cfb4d85` across a daily backtest, a
  **5m** backtest and a `paper --once` (8 artifacts hashed, plus `diff -r` on the paper
  `--out`) — verified per lane *and* on merged `main`, since three lanes each clean alone
  do not guarantee clean together.
- **A 24/7 daily bar closes at UTC midnight, and that was a choice (ADR-0053, KAN-706):**
  `default_is_complete` calls a daily bar finished once the clock's UTC **date** passes the
  bar's — a *session* rule, coherent only because the venue closes, and inherited by
  accident by anything that does not. A market with no close has no session: its daily bar
  is a rolling 24-hour window and the instant it shuts is a convention. **No new policy was
  needed** — `interval_is_complete(timedelta(days=1))` (ADR-0022) already *is* that rule,
  because `ts + interval` needs no calendar. Swept minute by minute over three days: on a
  midnight-stamped bar the two rules agree at **every one of 4,320** instants; at 4h/8h/13h
  stamps they disagree for **240/480/780** minutes and **every** disagreement runs one way —
  the session rule says *complete* while the window has not elapsed, i.e. it is early by
  exactly the stamp's offset and would hand a 24/7 strategy a forming bar. For US equities
  the same rule errs **late** whatever hour the provider stamps (a 20:00/21:00 UTC close
  precedes the date rollover), which is why the equity default **stays**: the interval rule
  on a session-open-stamped bar would withhold it 13.5 h past the real close. So a
  continuous market **drops the daily special case** rather than gaining a policy, and no
  `continuous_is_complete` was added — it would be a one-line delegation and a second
  callable `_policy_interval` must recognise (ADR-0035's reuse rule). The production diff is
  **docstrings and comments only: the AST is identical once docstrings are stripped**. The
  seam is genuinely reachable — `is_complete` is a `RecentWindowFeed` constructor parameter.
  `fetch_span`'s hardcoded equity calendar was **assessed, not refactored**: at
  `lookback=512` it over-asks a 24/7 source by **5.79x** at 1d and **21.39x** sub-daily
  (`(24/6.5) x (365/252) x 4`), the safe direction, so a continuous lookback cannot be
  truncated — one cost named, ~**10,953** bars/symbol/poll is **two** provider pages, not
  ADR-0047's one. 27 new fast tests, none using `SyntheticAdapter` or `FakeAdapter` for a
  24/7 claim (ADR-0040's lesson, third sighting), with both stand-ins' equity-shaped limits
  pinned so the file cannot be simplified back onto them; mutating the interval boundary
  turns 12 red, mutating it *into* the date rule 9, tightening `WINDOW_SLACK` 5.
- **Annualization was the US-equity session, hard-coded (ADR-0054, KAN-705):**
  `frequency.py` carried `TRADING_DAYS_PER_YEAR = 252` and `REGULAR_SESSION_MINUTES = 390`
  and returned `252 * (390 / interval_minutes)`, so `periods_per_year` — the **single** knob
  behind Sharpe, Sortino, Calmar, annualized return, turnover, return per unit exposure,
  alpha, IR and every ADR-0039 significance figure — was one market's year by construction.
  A 24/7 venue trades **365 x 1440**: at 5m the factor should be **105,120** and the code
  gave **19,656**, a **5.3480x** error and **2.3126x** in every Sharpe — and because the
  interval cancels, that ratio is identical at 1h, 30m, 5m and 1m, not just 5m; daily is
  1.4484x / 1.2035x. New `calendar.py` owns the vocabulary — a frozen validated
  `MarketCalendar(name, days_per_year, minutes_per_day)` with `US_EQUITY` (252 x 390, the
  former constants *exactly*) and `CRYPTO_24_7` (365 x 1440), and a registry whose
  `get_calendar` **raises rather than falling back to equity**, because a silent equity
  default *is* the bug. `Frequency` carries its calendar as a defaulted fourth field, so a
  `"5m"` on 24/7 is **unequal** to a `"5m"` on equity and the two cannot be conflated by a
  dict key; the crypto path is **keyword-only** (`parse(label, *, calendar=...)`), which is
  why **`cli.py` needed no change at all** — pinned by a test that introspects the
  signature. **The direction of the error is not what it looks like:** the equity factor is
  the *smaller* one, so it shrinks the magnitude — a profitable strategy is *understated*
  (conservative) while a **losing** one is flattered. Measured: a −3.73% 5m month scores
  Sharpe **−8.34** on 252 x 390 against **−19.28** on 365 x 1440 (annualized −34.05% vs
  −89.21%). And since total return and max drawdown do not scale with `periods_per_year` at
  all, a mis-annualized report pairs an **honest drawdown with a Sharpe from another
  market's year** — incoherent rather than merely biased. Additive throughout: `metrics.py`
  already threaded `periods_per_year` as a plain float and the two old constants survive as
  views onto `US_EQUITY`, so `report.py`/`data/synthetic.py` needed no change and **no
  existing test or golden was modified**. Reverting the derivation turns **16** red, all 16
  in the new module and none in the other 1,108 — which is itself the finding: nothing the
  bench already had could see this defect.
- **The risk defaults were an equity posture, and crypto got a bounded halt rather than
  wider numbers (ADR-0055, KAN-709):** measured through the real `Engine` on a synthetic
  series at **80% annualized volatility** (four times the default, drift held equal so vol
  is the only changed variable), the drawdown latch tripped in **20 of 20 seeds** — median
  first halt bar **250 of 2,610** — and then spent a median **90.5%** of the run refusing
  entries: independently reproduced on three seeds at 88.6–96.7% of the run halted, first
  halts at bars 85/196/298, returns **+11.72% / +1.02% / −17.72%** with **327/318/356**
  rejections, against **0 of 3** halts at equity volatility. ADR-0031's measured failure,
  arriving in year one and unanimously instead of merely likely — and **the caps are not the
  defect**, clamping 1–13 orders in 2,610 bars. So **halt recovery stops being optional and
  no number is widened**: `RiskConfig.crypto()` differs from `RiskConfig.equity()` (which is
  exactly the existing defaults, named so that choosing a market is a choice) in **one
  field**, `halt_cooldown_bars = 30`, pinned by a test that diffs the two configs.
  `crypto(halt_cooldown_bars=None)` is a **`ValueError`** — a 24/7 posture whose switch is
  permanent is the thing the preset exists to prevent. **Widening was measured and
  refused**, and the measurement is stronger than the argument: `max_drawdown_pct = 0.50`
  with recovery produced **0 halts and +539.93%** (a disabled guardrail with extra steps)
  and `0.35` still latching gave **−13.41%**, while the calibrated posture — the *unchanged*
  0.20 threshold plus the cooldown — produced **8 bounded halt episodes and +578.94%**, so
  it beats the widened one on return *while keeping the guardrail live*. The cooldown's
  floor is **arithmetic**: under `(threshold / per-bar sigma)²` bars it re-arms inside the
  move that tripped it (**16** bars here), and 30 is the next legible unit above; return
  falls monotonically past 30, so a return-maximizer would pick 5, which is below the floor
  and refused — **the criterion picked the number, not the return column**.
  `halt_recovery_drawdown_pct` stays `None` on evidence: alone at this volatility it
  re-armed *nothing* (ADR-0031 §2's deadlock under OR). Exits stay allowed while halted,
  asserted end to end — all 44 rejections in a crypto-posture run are BUYs, **zero** SELLs.
  `risk.py` gains **no executable line** (AST identical once docstrings are stripped): a
  posture is a `RiskConfig`, so there is no `if crypto:` and no second path. **The honest
  limit, in the ADR and in the tests:** a GBM series at crypto-like volatility **is not
  crypto** — no fat tails, no regime breaks, worst single-bar portfolio loss 9.29% across
  26,090 returns where real crypto has 20% days — so this establishes the *shape* of the
  failure, not the right level, and `max_daily_loss_pct` is left **off** precisely because
  nothing here can size it. The posture beats the latch on 10/10 seeds but beats *no* halt
  on only 4/10, asserted as a coin flip in both directions so it can never be read as free
  return.
- **An offline series for a market that never closes (2026-08-12, ADR-0056, KAN-830):**
  EPIC-87 was scoped believing `SyntheticAdapter` could already do this; running it said
  otherwise — **11 weekday-only bars** for 2021-01-01..15 at 1d, **7 bars stamped
  13:30..19:30** at 1h. The sharper measurement came after ADR-0054 landed: *the same 11
  weekday bars when handed a `Frequency` already built on `CRYPTO_24_7`*. The calendar
  reached the generator and was **silently ignored**, so the annualization basis was
  per-market while the data it annualized was not — a mismatch this epic's own sequencing
  created. That blocked KAN-708, because the required `integration` job may not leave the
  machine (ADR-0040), and it is that ADR's lesson a fourth time. The mode is now **the
  frequency's calendar and nothing else**: no new constructor parameter, no `get_bars`
  argument (pinned by signature introspection), no CLI flag, equity still the default. A
  separate `market=` flag would have kept **"24/7 bars annualized on 252 days"**
  representable — ADR-0054's exact defect one keyword away — so deriving the day shape from
  the calendar that already sets `periods_per_year` *removes* the combination rather than
  documenting it; and because the calendar is part of a `Frequency`'s identity, an equity
  `"1d"` and a 24/7 `"1d"` are two canonical series ADR-0030 cannot conflate by a dict key.
  **Exactly two day shapes**, and a third **raises at construction** rather than being given
  6.5-hour days: `MarketCalendar` carries no opening time, and a 1440-minute window opened at
  13:30 would spill across the UTC date `get_bars` groups by, corrupting the slot arithmetic.
  The GBM scaling follows the calendar too — measured, a configured `annual_vol` of 0.60
  realizes **0.6007** annualized on 365 (crypto) and **0.6014** on 252 (equity), per-step
  sigma ratio **√(365/252)**, so both markets get the volatility they asked for; the old 252
  divisor on a 365-day year produced **0.7091**. ADR-0053's **UTC midnight** is adopted for
  generation deliberately, not inherited: the daily bar and its intraday grid must share an
  anchor or the bridge's last bar would not land on the daily close. Verified — 15 bars for a
  15-day span **including Saturdays and Sundays**, hourly bars covering 00:00→23:00 with
  **zero** non-1h gaps, and the last hourly close equal to the daily close on **11 of 11**
  days. **Proving the guard produced the better finding:** reverting the index to the weekday
  count left *every* range-independence test green, because a wrong-but-pure position
  function is still pure — **ADR-0030 constrains purity, not injectivity** — and under the
  weekday index a Saturday and Sunday returned byte-identical bars with nothing objecting.
  Injectivity is now pinned directly (212 consecutive days, all distinct). Reverts turn
  3/19/4/14 red per hunk; 45 new fast tests; equity byte-identical across all eight
  artifacts. **Unverified against any crypto venue** (no credentials, no network call):
  whether a real provider stamps daily bars at UTC midnight, and whether a crypto endpoint
  answers an absurd start with an empty response — **this adapter clips to `EPOCH` in both
  modes**, so it is *more forgiving than a provider may be* and must not be used to test
  bounded-window behaviour, which is pinned by a test rather than left to be discovered.
  Also pinned as characterizations: no inception date, no maintenance window, still GBM (a
  20% down day is ~6.4σ at 60% vol, where real crypto has them).
- **Selecting a market is one explicit flag, with a guard for the day someone forgets it
  (2026-08-12, ADR-0057, KAN-835):** `--market us_equity|crypto_24_7` (aliases
  `equity`/`crypto`) on `backtest`/`paper`/`sweep` selects the **calendar** (ADR-0054), the
  **completeness policy** (ADR-0053 — a continuous market gets `interval_is_complete` at
  *every* interval, daily included) and the **risk posture** (ADR-0055) at once. The values
  *are* the calendar registry's names, so a market has one spelling; an unknown market exits
  2, and a calendar with **no posture cannot be selected at all** rather than inheriting
  equity's limits — `get_calendar`'s rule applied to postures. **Explicit, not derived from
  symbol shape**, because Alpaca's crypto format is unmeasured (KAN-708) and derivation would
  make the annualization basis a property of a *filename* under `--source csv`. But
  forgetting the flag is exactly the silent flattering number this epic exists to prevent, so
  a **shape guard refuses** crypto-shaped symbols (the segment after `/`, `-` or `_` is a
  known quote currency) on a market that closes — **exit 2 before any fetch, no artifact
  written**, naming each offending symbol and the fix, with **no override flag** (a flag you
  set once is a flag you forget is set; the cure for a false positive is narrowing the rule).
  Narrow by design and verified: `BRK-B` and `BF-B` run untouched, and all 30 curated basket
  symbols are pure alpha. One-directional, because an equity-shaped ticker under `--market
  crypto` is a typed choice and a legitimate continuous symbol may be a bare `BTC`.
  **Precedence is stated rather than accidental: an explicitly-passed risk flag always wins,
  every limit left unset comes from the posture** (the cap flags now default to `None`, the
  "not chosen here" idiom `--target-vol` already used, and on `us_equity` they resolve to the
  old literals), with `--no-guardrails` beating both — so **a crypto run cannot be talked
  into a latching halt from the CLI**, there being no flag that spells cooldown `None` and
  `0` failing validation. `result.json` gains one additive `market` key and
  `_resolve_periods_per_year` parses the label **on that market's calendar**, closing the gap
  ADR-0054 recorded against itself; `RESULT_SCHEMA_VERSION` stays **1**. Equity is
  byte-identical apart from that single JSON line — `equity_curve.csv` ×3, `paper_state.json`
  and `paper_session.log` all match the `cfb4d85` baselines, the diff is exactly
  `> "market": "us_equity",` in all three runs, and **popping the key reproduces the
  baseline payload digest exactly**, so no metric moved. Landing on ADR-0056 made `--market
  crypto --source synthetic` a genuinely continuous run with **no CLI change of its own**:
  181 bars including **52 weekend bars** where equity gives 129 weekday-only. It also turned
  two of this lane's own tests red on CI's merge with the new `main` — a real semantic
  collision that file-level ownership could not prevent and only CI-tests-the-merge caught,
  so the rescaling claim was rewritten onto `--source csv` where the bars are identical
  across markets by construction. Six mutations turn 1/3/4/3/2/11 red. Still open: no real
  continuous data source (KAN-708); `gen-data`/`dashboard`/`verify-universe` have no
  `--market` and exit 2 if given one; the dashboard carries `market` but does not render it;
  `gen-data` cannot write 24/7 bars though the generator now can; `fetch_span` and
  `MIN_LIVE_EMPTY_POLLS` are still equity-shaped; and `risk.py`'s `_TRADING_DAYS = 252` is
  now *reachable in combination* with a 365-day market via `--market crypto --target-vol`.
- **Where the crypto groundwork stands, and what is still equity-shaped:** a **real crypto
  backtest runs end to end today** — `trading backtest --market crypto --source alpaca
  --symbols @crypto10` fetches live continuous bars, annualizes on 365 × 1440, runs under the
  bounded-halt posture, and records the market in `result.json`; `--source synthetic` does the
  same offline. ADR-0058 (KAN-708) closed the "no real continuous data" gap and **converted
  most of ADR-0053..0057 from arithmetic into observation** — UTC-midnight daily stamping, no
  weekend gap, the forming bar ADR-0053 withholds, ADR-0057's shape rule (complete: all 73
  venue assets slash-separated, all four quote codes already listed), and ADR-0055's posture
  on real data. Verified independently by the PM on `43a7d0c`: a 2024 `@crypto10` run gives
  **367 continuous bars** with **2 halt episodes, both re-armed, 0 in force**, and
  `verify-universe --symbols @crypto10` returns **10/10 usable** with no `--market` needed.
  What is still **not** measured is the *cost* side (**KAN-707**) and the divergence number
  (**KAN-710**) — and note the venue's ~25 bps fee is taken **in the received asset**, so
  `Fill.commission` is `0.0`, `filled_qty` is gross, and ADR-0038's report **structurally
  cannot see it** (it compares prices; the fee is taken in quantity).
  Still equity-shaped in shared code: `data/recent_window.py`'s `fetch_span`
  (`RTH_SESSION`/`CALENDAR_DAYS_PER_SESSION` — over-asks a 24/7 source 5.79× at 1d and
  21.39× sub-daily, the safe direction, assessed not refactored) and `MIN_LIVE_EMPTY_POLLS`;
  `risk.py`'s `_TRADING_DAYS = 252`, which ADR-0055 left documented rather than fixed and
  ADR-0057 made **reachable in combination** with a 365-day market via `--market crypto
  --target-vol`, where it would allow a vol-targeted book **20.4% more gross** than it asked
  for; and `halt_cooldown_bars`, still a **count not a duration** — ADR-0049's unit mistake
  again, 30 bars being six weeks of an equity calendar, 30 days of a 24/7 one and 2.5 hours
  at `5m`, with no conversion and no warning — now **witnessed rather than reasoned**: a real
  2024 `@crypto10` run's two halt episodes ran 04-30→05-30 and 09-01→10-01, i.e. exactly 30
  calendar days each. Also unwired: `gen-data` cannot write 24/7 bars though the generator now
  can, and the dashboard carries `market` without rendering it. New since ADR-0058:
  `sizing.SHARE_PRECISION = 6` rounds a full exit *up* past a 9-decimal crypto holding — the
  broker trims the dust, but the equity-shaped root cause is named and unfixed because
  repairing it moves every published equity figure; `Bar.volume: int` truncates fractional
  crypto volume (`0.147` → `0`, read only by the opt-in ADV screen); and a **token
  redenomination has no corporate-actions record on this venue**, so it would reach a backtest
  as an uncaught cliff.
- **A sweep annualized every trial at 252, whatever the interval (2026-08-14, ADR-0059,
  KAN-840):** `sweep.py` called `metrics.compute(result)` with no basis, so every trial took
  the default however the bars were spaced — `trading sweep --interval 5m` reported a US-equity
  **daily** year, understating Sharpe/Sortino/Calmar/annualized return/turnover by
  **8.8318×** = `sqrt(19656/252)` (2.55× at 1h, 3.61× at 30m, 19.75× at 1m), and inverting
  `annualized_return` so a **+2.52% month printed as 0.351%**. ADR-0054's defect one module
  along, pre-dating the crypto epic. **The card's stated mechanism was wrong and the truth is
  worse:** `cli._sweep_significance_block` already passed the *correct* `freq.periods_per_year`
  — and applied it to `trial_sharpes()`, which were annualized at 252. One calculation, two
  years: `observed_sharpe` came out **right** while `null_best_sharpe` was **8.83× too low**
  and the deflated probability read too high — the ADR-0039 correction too weak, in the
  flattering direction. Not uniformly wrong (which is monotonic and self-consistent) but
  **incoherent**, and visible on stdout the whole time: a 5m table called the winner `0.593`
  while the block four lines below called the same run `observed +5.24` (reproduced by the PM
  on `main` before merging). **`--folds` had it too, silently** — `run_walk_forward` shares
  `_run_combo` and prints fold Sharpes with nothing to contradict them. Fixed by threading the
  **basis, never the interval** (ADR-0022's adapter-construction seam intact, no sniffing):
  `_run_combo` takes a **required** `periods_per_year`, the two public entry points default
  theirs to the equity daily year, and the CLI passes `freq.periods_per_year`. Both summaries
  now **record the basis they were scored on**, and `deflated_winner` **raises** on an explicit
  basis that disagrees — ADR-0056's move, the mixed-basis calculation is unrepresentable rather
  than merely unlikely. ADR-0057's `_sweep_basis_caveat` is **deleted**: it existed only to
  announce this defect. **Equity byte-identical by hash**, with a *daily* sweep as the cleanest
  control since 252 is correct there. 15 new tests; mutations turn 9/3/8/1/5/1 red — and one
  **survived the first pass**, because nothing exercised `sweep --folds` at a non-daily
  interval. Still open: nothing checks the basis matches the interval the *adapter* was built
  at, and **KAN-677** (walk-forward prints no deflation of its own) is untouched.
- **A 24/7 venue trades, and Alpaca disagrees with itself about how to spell a symbol
  (2026-08-14, ADR-0058, KAN-708):** EPIC-87's data hole closed — `backtest --market crypto
  --source alpaca --symbols @crypto10` and `paper --market crypto --broker alpaca --live` both
  run end to end, and this is the first card that could **observe** rather than reason about a
  continuous venue. **The seam was right:** crypto rides the `AlpacaClient` calls that already
  exist, and `AlpacaBroker` gained **no asset-class-aware logic at all** — the poll loop,
  terminal statuses, ADR-0036's `(symbol, side)` duplicate key and ADR-0020's
  reconcile-from-the-account all held against a real crypto fill. The venue is a **client
  construction property selected by the market's `MarketCalendar`**, not a new
  `--asset-class` flag — ADR-0056's argument reused, so "crypto bars annualized on a 252-day
  year" stays unrepresentable and `cli.py` needed no new option. Five defects, each a failing
  test then a fix. **(1)** An order echoes `BTC/USD`; the **position it creates reports
  `BTCUSD`** — reconciled under that key a holding is invisible to sizing and the guardrails,
  so gross exposure reads zero and the run buys the same coin every bar, silently.
  `list_positions` canonicalizes from the venue's own asset listing; a longest-quote-suffix
  rule reproduces it on all 73 pairs with zero collisions (independently re-verified by the
  PM) and is pinned as a **nightly contract test rather than shipped as a second mechanism**.
  **(2)** `TimeInForce.DAY` is refused `422`/`42210000`, so every crypto order would have
  failed — *tidily*, as a legible ADR-0041 rejection, while the session traded nothing; crypto
  is GTC, and the cost is that an unfilled crypto order **never expires**. **(3)** A live
  session **could not sell what it held**: `sizing.SHARE_PRECISION = 6` rounds a full exit *up*
  past a 9-decimal holding (`requested 13.338989, available 13.33898895`) — ADR-0011's only
  exit, blocked, about half the time. **(4)** `cancel_order` was **not** idempotent on a
  *filled* order — ADR-0036's contract was established with the market shut, so no fill had
  ever been cancelled. **(5)** ADR-0034's live IEX default is now equity-only —
  `CryptoBarsRequest` has no `feed` field. **ADR-0047 gains a third behaviour and it is the
  worst one:** crypto answers `datetime.min` with **one** bar, not zero — a non-empty answer
  trips neither per-symbol absence (ADR-0035) nor the universe-wide ERROR, so a session would
  prime one bar and look healthy. The bounded window already prevented it; it is now asserted,
  and ADR-0040's lesson is pinned for the **fifth** time. **The honesty that matters most:**
  Alpaca paper crypto fills are **simulated, not routed**, and here that is a headline rather
  than ADR-0052's footnote — the venue charges **~25 bps taken in the received asset** while
  the bench models 5 bps of slippage and no commission, and the session's three paired fills
  came back at **8/35/44 bps realized against 5.00 modelled — the opposite direction from
  equities, i.e. optimistic**. n=3 against `MIN_PAIRED_FILLS = 30`, so that is a direction, not
  a measurement; **KAN-710 owns it**. The binding order floor is a **$10 notional**, an order
  of magnitude above the published `min_order_size`, so no minimum-size gate was built — it
  would be a false negative. `crypto10` ships with an explicit caveat: the worst survivorship
  bias in the repo, because Alpaca's 73-asset listing is itself a survivor filter `blue20` does
  not have. Equity byte-identical across all 7 golden artifacts; `RESULT_SCHEMA_VERSION` stays
  **1**. Nine mutations turn 2/2/2/1/2/3/1/2/1 red — three initially turned **0**, including a
  string-slicing test that silently matched the whole file after a ruff reformat.
- **Costs are per-market, and the crypto fee is sourced rather than fitted (2026-08-16, ADR-0060,
  KAN-707):** `CostConfig` modelled commission-free US equities, and `commission_per_share`
  cannot express a fraction of notional at **any** setting — the conversion between them *is*
  the price — so from ADR-0058 until now `--market crypto` priced a ~25 bps venue as **free**.
  Measured on a real backtest: adding the fee took a 2023 three-coin run from **+12.56% to
  +8.55%**, Sharpe 1.79 → 1.23, and `--taker-fee-bps 0` reproduces the old figure **exactly**,
  so the fee is provably the only change (independently reproduced by the PM). A **third term**
  `taker_fee_bps` is added rather than the existing one restructured — price, dollars-per-unit
  and fraction-of-notional are three different physical quantities — and
  `CostConfig.equity()`/`.crypto()` follow ADR-0055's shape: a value not a branch, differing in
  **one field**, with `slippage_bps` **held at 5.0** because ADR-0052 refused to re-tune on 60
  paired fills and crypto has 3. `--market` selects costs as its **fourth seam**, and
  `_MARKET_COSTS` refuses a market with no researched cost model rather than falling back —
  the sharper case of ADR-0054's rule, since here the equity default is *free*.
  **The number is published and measured, and the two agree exactly:** Alpaca's tier-1 taker is
  0.25% (docs read 2026-08-14, page stamped "Updated September 24, 2025"), giving
  `1 - 0.0025 = 0.9975` against KAN-708's independently measured `0.99749936` / `0.99750000`.
  Two directions, same number. **The account is now at tier 2**, verified by the PM by
  reconstructing trailing 30-day crypto notional from closed orders — **$100,636.53 across 53
  filled orders**, crossing the $100K boundary *during KAN-708's own session* — so a run today
  is charged **22 bps, not the 25 the default models**. That settles two ADR-0058 unknowns:
  **the paper venue does simulate volume tiering**, and **the fee is not per-pair**. The
  constant stays at tier 1 because a fresh account starts there and it is the most expensive
  taker row, i.e. the conservative direction; `--taker-fee-bps` is the correction, and this is
  recorded as the one thing modelled deliberately slightly wrong. **The headline limit:**
  ADR-0038 compares **prices** while this fee is taken in **quantity**, so the one instrument
  that validates a cost model **cannot see its largest crypto term** — the summary prints it
  marked `NOT MEASURED BY THIS REPORT`, and **KAN-710 inherits that**. The fee is deliberately
  **not** folded into the fill price: that would buy visibility by fabricating a 25 bps
  divergence against every real fill. Charging it in cash keeps `apply_fill` the single
  accounting path, at the cost of **funding** — measured, entry rejections roughly double
  (27 → 52 over 50 seeds) while **0/50 runs end flat**, ADR-0037's retry absorbing it. Equity
  byte-identical across all 7 artifacts; `RESULT_SCHEMA_VERSION` stays **1** (nothing added).
  Nine mutations turn 8/3/12/1/2/5/1/2/1 red — **three initially turned 0**, because every test
  built its broker directly and none exercised `cli.py` (ADR-0040's lesson, sixth sighting).
- **The crypto fill cost, measured — both terms, separately (2026-08-16, ADR-0061, KAN-710):**
  ADR-0060 shipped `taker_fee_bps` sourced from Alpaca's published schedule but unseen in a
  session, and `slippage_bps = 5.0` was still the equity constant, never checked against crypto.
  A live `sma_crossover`/`@crypto10` 5m session (`--market crypto --divergence --max-position
  0.01`, the cap chosen against the fee tier, not convenience, so turnover could not cross a
  volume boundary mid-measurement) made **two independent measurements** and kept them apart —
  one is a price, one is a quantity, combined once at the end. **The fee, exact arithmetic on
  observed quantities:** the coin-side ledger (closing position vs. `bought - sold`) gives
  **22.0000 bps identically across all eight pairs traded**, spanning four orders of magnitude in
  unit price (`DOGE/USD` at 14,271 units vs. `ETH/USD` at 0.53) — confirming the fee is not
  per-pair (ADR-0060 §5 had inferred that from two pairs agreeing to four decimals) and retiring
  ADR-0058's ambiguity: its 8→44 bps divergence spread was **entirely price slippage**, not a fee
  difference. The cash-side ledger agrees at 22.0806 bps (the 0.08 bps gap is $0.06 across eight
  sells, consistent with cent rounding), and cash debited on a buy equals gross notional to
  **$0.0003 across $7,964** — the venue takes nothing out of the reported fill price, which is
  what makes the two measurements genuinely independent. Against the published schedule this is
  **exact**: tier 2's taker row is 22 bps, and the account's own trailing-30-day notional
  (reconstructed from closed orders, `scripts/crypto_fee_reconcile.py`) confirms tier 2 held
  throughout. **The slippage, n=11 paired fills, is only an observation** —
  `MIN_PAIRED_FILLS = 30` is not met, and the report says so: mean **+13.02 bps** against the
  5.00 bps model (median +14.29, stdev 10.59, range -4.83..+26.83; buy +9.14 bps n=8, sell
  +23.39 bps n=3), a naive 95% CI of +6.77..+19.28 that excludes 5.00 — **but 8 of the 11 rows
  share one market instant** (`sma_crossover`'s opening entry burst, an ADR-0042 warmup artifact:
  every symbol already in signal enters simultaneously on the first live bar), so effective n is
  nearer 4 than 11 and the interval is understated, not confirmatory. **THE FINDING:** the same
  instrument, same model constant, two asset classes, **opposite signs** — equities (ADR-0052,
  n=60) measured 0.51 bps against the 5.00 bps model, conservative by 4.49; crypto measures
  +13.02, optimistic by 8.02. So the modelling error is a property of **the venue**, not of the
  measurement method. No constant moved: this is Alpaca's *simulated* crypto fill model, not a
  routed one, so it is our cost model checked against Alpaca's, and only routed execution could
  settle the level. **Design lesson carried forward:** the binding constraint on reaching
  `MIN_PAIRED_FILLS = 30` was fill *rate* (an hour bought 11 pairs, not session length) — a longer
  session buys more of the same opening-burst artifact, not independence; the fix is a different
  experiment (more symbols, more sessions, or a strategy that doesn't cluster entries), not a
  longer one. Also newly measured: the divergence reference price goes stale when Alpaca's own
  crypto tape skips intervals (`LINK/USD` at 100.3% of possible 5m bars over a day, `ETH/USD` at
  47.6%, `BONK/USD` 95.5% vs `SOL/USD` 58.3% — untreatable by coin-size intuition), which widens
  the crypto error bar by an unknown factor beyond the equity case's ~0.4 bps IEX print
  difference; `fill_divergence.csv` gained `reference_ts`/`reference_lag_seconds` and the report
  prints a staleness block only when the tape actually skipped (byte-identical on a dense equity
  tape). In this run staleness was nearly absent (10/11 references exactly one interval old), so
  the +13.02 bps mean is not a staleness artifact here — but the coverage table says a longer or
  thinner-pair run will not be so lucky (tracked as **KAN-863**).
- **A cross-invocation trial ledger widens the deflation, and cannot widen its spread
  (2026-08-17, ADR-0062, KAN-858):** `deflated_sharpe`/`assess_significance`/
  `SweepSummary.deflated_winner` (ADR-0039) only ever saw one invocation's trial
  count, so an operator who hand-tried six strategies across twenty sessions had a
  correction systematically too generous in exact proportion to how much research
  was actually done. `trading.ledger.TrialLedger` is a plain append-only JSONL file
  — one `TrialRecord` per invocation (command, strategy, symbols, range, interval,
  market, trial count, observed Sharpe, an as-yet-unenforced `hypothesis` string),
  durable the same three-call way `DivergenceJournal` (ADR-0048) is, tolerating a
  torn final line from a crash but raising on any other corruption. New
  `backtest --ledger PATH --hypothesis TEXT` / `sweep --ledger PATH --hypothesis
  TEXT` append to it and widen `deflated_sharpe`'s new keyword-only `prior_trials`
  — the **count** only, never the spread (`sharpe_stdev` still comes from this
  invocation's own trials alone, proved never to make significance easier to claim
  as `prior_trials` grows). Defaults to `0` everywhere, so every pre-ledger call
  site is byte-for-byte unchanged. `--folds` walk-forward is **not** wired to it
  (KAN-677 remains open). Unblocks KAN-862's pre-registration playbook, which
  needs somewhere to put a hypothesis before it can enforce it was written first.
- **The research playbook: pre-registration and the kill criteria (2026-08-18,
  KAN-862):** `docs/research-playbook.md` is the repeatable hypothesis-to-live-capital
  loop this bench's validation tooling exists to enforce, written operationally like
  `docs/monday-divergence-run.md` rather than as an essay — 11 steps, hypothesis
  (naming the mechanism **and** the counterparty) through freeze-universe/costs/OOS,
  cheap in-sample kills, `sweep --ledger --hypothesis` IS optimisation, one true OOS
  shot via `--folds`, a robustness battery, cumulative-ledger deflation, portfolio
  fit, paper incubation, micro-live, and scale/retire against criteria written at
  step 1. Every worked command was actually run and its real output pasted in. Names
  what's still a gap rather than describing it as built: at the time it was written,
  no `--folds`↔`--ledger` wiring and `paper` had neither `--bootstrap` nor
  `--ledger` (both since closed, ADR-0074/KAN-677), no portfolio-fit correlation CLI
  (still library call only), and the robustness battery's parameter
  heatmap/regime-split/Monte Carlo items were still open — see the three bullets
  below, landed the same day.
- **A sweep's parameter cliff is now visible (2026-08-18, ADR-0065, KAN-620):** a
  flat, best-first sweep CSV couldn't answer whether a winning combo sits on a
  plateau or a spike a real search would not reliably land on again.
  `sweep.neighbor_stability` (+ `SweepSummary.combo_scores`/`stability`) looks up
  each combo's immediate neighbour in every swept grid dimension — positionally in
  the grid's own list order, holding other parameters fixed — and reports the
  combo's own score next to the mean of whichever neighbours also ran;
  `gap = score − neighbor_mean` names the cliff, and a missing/rejected neighbour is
  excluded rather than zeroed. Read-only reporting on top of what `run_sweep`
  already computes: `SweepSummary` gains one additive `grid` field, nothing about
  ranking or the existing CSV changes. CLI: `sweep --stability` (off by default)
  writes a sibling `*_stability.csv` and prints a plain ASCII heatmap for a
  two-`--param` grid; combined with `--folds` it prints a note and writes nothing —
  walk-forward has no stability view of its own yet (same shape as KAN-677's gap).
- **Point-in-time S&P 500 universe on free data (2026-08-18, ADR-0064, KAN-631):**
  rescoped from "buy PIT data" to "fix what free data allows, measure what remains"
  after the owner ruled out a paid vendor. `trading.data.sp500_membership`
  reconstructs real S&P 500 membership for any date from a committed, MIT-licensed,
  Wikipedia-derived fixture (`tests/fixtures/sp500_membership/sp500_changes.csv`,
  694 change-rows). The card cited a thinner secondhand dataset recommending a
  ~2010 usable floor; measured directly against the fixture actually used, coverage
  is denser than that (10-42 change-dates/year in every decade from 1996 on, three
  corporate-history spot checks — TSLA, FB→META, GM — all exact), so this documents
  **1996-01-02** as the usable floor instead. Fixes only the *selection* half of
  ADR-0027's survivorship bias — the *price* half stays broken (yfinance has no
  delisted-name history) and is now **measured**: a real 2007 S&P 500 sample came
  back 34-48% untradeable on free data vs. 8-18% for today's membership sampled the
  same way, and the return/Sharpe comparison itself flipped sign between two random
  50-name draws — reported as noise, not averaged into a false-precision number.
  ADR-0027 is amended, not closed. Russell 2000/S&P 1500 have no free PIT source
  and are not approximated (an IP constraint, not a budget one).
- **Regime-split metrics (2026-08-18, ADR-0066, KAN-621):** a 21-year Sharpe
  averages the dot-com bust, the GFC, and the 2009-2020 bull run into one number —
  `metrics.compute_regime_report` splits the same `PerformanceMetrics` `compute`
  already produces by two independent trailing regime axes over a run's own equity
  curve, each split at the run's own median: **volatility** (trailing 20-bar
  realized vol, annualized) and **trend** (trailing 20-bar Kaufman efficiency
  ratio). The two axes are reported separately, never crossed, so an already-thin
  sample isn't quartered a second time. A thin regime slice is computed and printed,
  never hidden, flagged via `RegimeMetrics.underpowered` (reusing
  `MIN_BOOTSTRAP_OBSERVATIONS`). Purely additive and opt-in:
  `backtest --regimes/--no-regimes`, off by default, computed once and shared
  between the terminal summary and `result.json`. One deliberate schema asymmetry:
  `result.json`'s `regimes` key is **omitted entirely** (not `null`) when absent —
  unlike `significance`/`benchmark_metrics` — because the always-present-null shape
  was measured to move the hash of a plain run that never touches the flag.
  `RESULT_SCHEMA_VERSION` stays **1**. Not wired into `paper`/`sweep`.
- **Monte Carlo path shuffling (2026-08-18, ADR-0067, KAN-859):**
  `metrics.monte_carlo_shuffle` reshuffles a run's own per-bar returns into
  thousands of random *permutations* — every return used exactly once, never a
  resample-with-replacement like ADR-0039's stationary block bootstrap — and places
  the run's real, path-ordered max drawdown against that empirical distribution:
  did this run's own sequence of losses cluster unusually badly, or was it unusually
  fortunate? Complements ADR-0039 rather than duplicating it: the bootstrap answers
  "how uncertain is this Sharpe"; shuffling answers "did the ORDER matter". The
  annualized Sharpe is mathematically invariant to any permutation (mean/variance of
  a multiset don't depend on order) — measured directly at `0.0` maximum deviation
  across 2,000 reshuffles of two fixtures — so it is reported **once**, beside the
  bootstrap CI, never as a fabricated "distribution"; max drawdown is not invariant,
  proven with a hand-built pair (same five `-5%` losses clustered vs. spread among
  twenty `+1%` gains: 22.62% vs. 9.27% drawdown, identical Sharpe). Wired as
  `backtest --monte-carlo/--monte-carlo-resamples/--monte-carlo-seed`, off by
  default, mirroring `--bootstrap`'s exact shape; the `result.json` `"monte_carlo"`
  key is **omitted** (not `null`) when absent, matching `regimes` rather than
  `significance`'s always-null convention. `RESULT_SCHEMA_VERSION` stays **1**.
- **Time-series trend-following, long-or-cash (2026-08-23, ADR-0070, KAN-640):**
  `trend_following` joins the registry — per-asset absolute momentum (classic
  12-1: 252-bar lookback, 21-bar skip of the most recent month), long-or-cash,
  monthly rebalance, equal-weighted across whichever subset of the universe
  currently signals a positive trailing return (not the whole universe, unlike
  `momentum.py`'s existing normalization). New `trend_etfs` basket (12 liquid
  ETFs: SPY, QQQ, IWM, EFA, EEM, XLE, XLF, TLT, IEF, GLD, DBC, UUP) spans
  equities/international/bonds/commodities/currency, sharing 8 names with
  `core10`'s reduced-survivorship-bias reasoning. Measured on real yfinance data
  2007-2023: under default guardrails the drawdown kill switch permanently
  latches in the 2008 and 2020 crashes (ADR-0031/0055's documented failure mode,
  now reproduced on a third strategy family) — with `--halt-cooldown-bars` letting
  it re-arm, the strategy returns **+68.16%** (Sharpe 0.36, max drawdown 21.85%,
  Correlation to SPY 0.66) against SPY's own **+326.13%**, the modest-standalone/
  diversification-focused profile the strategy is expected to have. EPIC-105's
  first landed card (1/5). Portfolio-level correlation/drawdown benefit is
  KAN-641's job, not measured here. Vol-scaled weighting deliberately not built
  (`indicators.rolling_std` is price-level, not return, volatility).
- **Turnover/cost-budget check (2026-08-23, ADR-0068, KAN-860):** cost drag =
  annual turnover × effective one-way rate, made a computed, always-reported
  figure (`metrics.assess_cost_budget`) instead of arithmetic an operator did by
  hand — the exact multiplication ADR-0060 already used informally (1454%
  turnover, 25 bps, 3.6% predicted vs. 4.0pp measured). The effective rate is
  reconstructed from the run's own fills, notional-weighted across
  `slippage_bps`/`symbol_slippage_bps` (ADR-0063 tiering)/`taker_fee_bps` —
  never a caller-supplied flat guess — so a `--liquidity-tier-adv` run is
  checked against the rate it actually traded at. Reporting only, ADR-0029's
  shape: `backtest --cost-budget-pct` warns loudly when a run's predicted drag
  exceeds the stated budget, never vetoes an order. Verified offline: an hourly
  crypto `sma_crossover` run at 33989% turnover / 30 bps predicts 101.97% drag
  against a 1% budget and fires; `buy_and_hold` on the same market stays under
  budget silently. `result.json`'s `cost_budget` key is additive and **omitted**
  (not `null`) when absent, matching `regimes`/`monte_carlo`.
  `RESULT_SCHEMA_VERSION` stays 1. Not wired into `sweep`/`paper` yet.
- **Cost-sensitivity sweep (2026-08-23, ADR-0069, KAN-618):**
  `sweep.run_cost_sensitivity_sweep` re-runs a plain sweep's own winning combo
  across a slippage-bps grid, holding parameters fixed;
  `CostSensitivitySummary.edge_death` interpolates the bps level where
  Sharpe/total return crosses zero (`already_dead`/`survives_grid` when the
  crossing sits outside the tested range). Refuses to combine with
  `CostConfig.symbol_slippage_bps` tiering (ADR-0063) — sweeping the flat rate
  wouldn't move a tiered symbol's effective rate, silently under-reporting its
  sensitivity. CLI `sweep --slippage-sweep 5,10,25,50` (off by default) writes a
  sibling `*_cost_sensitivity.csv` and prints the concrete crossing point — closes
  the "cost fragility" gap this doc had flagged as manual-only. Measured on
  synthetic data: `sma_crossover`'s edge dies at **~29.15 bps** (5.8x the 5 bps
  default) while `equal_weight` survives the whole 5-50bps grid (only 13% Sharpe
  decay, 0.981 → 0.856), tracking each strategy's turnover (1362.97% vs 238.43%,
  5.7x). Not yet wired into `--folds`, same gap shape as `--stability`/`--ledger`
  there.
- **Diversified baseline as a mandatory second bar (2026-08-23, ADR-0071, KAN-641):**
  `backtest --diversified-baseline` (off by default) runs naive `equal_weight` over
  `--baseline-basket` (default `@core10`) under the run's own cash/costs/unconstrained
  guardrails and reports it exactly like `--benchmark` — total return, the
  never-invested honesty check, and beta/alpha/correlation/IR
  (`metrics.assess_diversified_baseline`, `DiversifiedBaselineReport`).
  `cli._run_benchmark` is generalized to any strategy/symbol-list pair (not just
  `buy_and_hold` + one symbol) so both comparisons share one code path. Measured on
  real yfinance data 2015-2023 (`AAPL,MSFT,GOOGL,AMZN,JPM`): `sma_crossover` beats
  SPY by +2.34pp and the diversified baseline by +53.66pp; `mean_reversion` is
  honestly flagged as underperforming both (-77.29pp vs SPY, -25.98pp vs baseline).
  `result.json` gains an additive, omitted-when-absent `diversified_baseline` key
  (regimes/monte_carlo/cost_budget convention); `RESULT_SCHEMA_VERSION` stays 1. Not
  wired into `sweep`/`paper`; no paired-bootstrap win rate against it yet. EPIC-105
  is now 3/5.
- **`--target-vol`, measured on real data for the first time (2026-08-23, KAN-638,
  measurement only — no code change):** tested `trend_following`/`@trend_etfs`
  (2006-2024, spans GFC/COVID/2022) and `sma_crossover`/`@blue20` (2013-2024). Real
  result: a modest, directionally consistent but not statistically distinguishable
  Sharpe gain — `trend_following` 0.45→0.50 at a 10% target (1 fewer halt episode: it
  de-risked into the 2020 COVID spike, 0.75 vs 0.86 gross exposure on 2020-03-18, and
  dodged the latch entirely), `sma_crossover` 1.37→1.43-1.44 at a 5-10% target,
  trading ~90pp of total return away at the tightest setting. Bootstrapped 95%
  Sharpe CIs overlap heavily across every target level tested (0.05/0.10/0.15/0.20)
  — real effect, small sample. **SPY's own unconstrained Sharpe measured 0.89 over
  2013-2024** (independently re-verified: exact match) — not the ~0.42 sometimes
  quoted in planning docs and Pandan cards, which is stale/period-dependent; both
  sma_crossover variants clear it at 98-99% paired-bootstrap win rate. No defect in
  `risk.py`'s vol-scale formula — matches ADR-0015 exactly, verified on the exposure
  trace and at an extreme target (0.001, no crash). **Real trap found, not a bug:**
  any multi-year backtest spanning 2008 or 2020 trips the default drawdown latch and
  freezes for the rest of the run unless `--halt-cooldown-bars` is set — a naive
  `--target-vol` run without it hit the 20.4% floor in 2009 and died to -10.88% over
  18 years, which reads as "vol-targeting failed" rather than "the unrelated
  guardrail latched."
- **`@sp500` universe sigil for cross-sectional strategies (2026-08-23, ADR-0072,
  KAN-639):** `_parse_symbols` resolves `@sp500` via point-in-time S&P 500
  membership (ADR-0064) as of the run's own `--from` date — not today's list, which
  is the exact survivorship trap `blue20` already documents — wired into
  `backtest`/`paper`/`sweep`/`gen-data` and `--baseline-basket`. A **static
  snapshot resolved once**, not a membership that mutates mid-run (that needs an
  engine-level mutable universe, KAN-633, deferred). `--sector-map @sp500` is
  refused (no committed sector map for 500 names); a command with no date in scope
  (`verify-universe`) gets a dedicated error rather than silently falling back to
  today's membership. Real yfinance measurement, 2015-2023: `@sp500` as of
  2015-01-01 resolves **499** real historical constituents vs today's 503, only
  **311 (61.8%)** overlap (independently re-verified: exact match) — the turnover
  the fix targets. Absence rate on real yfinance data: 122/499 (24.4%) PIT-2015
  names had no bars vs 11/503 (2.2%) for today's membership, an 11x difference
  replicating ADR-0064's 2007 finding at a different era. The return comparison
  itself is noisy at this sample size (both universes beat SPY and the diversified
  baseline under `--halt-cooldown-bars`, but disagree on which wins) — only the
  absence-rate finding is trustworthy here, consistent with ADR-0064's own caution.
  Two pre-existing free-data gaps surfaced, not fixed: `BRK.B`/`BF.B` 404 on
  yfinance from a dot-vs-hyphen ticker mismatch between the ADR-0064 fixture and
  yfinance's convention, and a plain 404 for a still-listed name (`BK`)
  misclassified as historical absence by the rate-limit-only refusal detector
  (ADR-0032/0040). EPIC-105 is now 4/5.
- **Crypto universe screened by venue tape density, not market cap (2026-08-23,
  ADR-0073, KAN-863):** `trading.tape_density` (`screen_by_tape_density`, sibling
  to the ADV screen) measures actual/expected bar coverage over a pre-backtest
  formation window, reusing `MarketCalendar`/`Frequency` for the 24/7 day-shape
  math rather than re-deriving it. New `AlpacaClient.list_assets()` (8th seam call)
  enumerates the venue's real listing rather than a hand-guessed candidate set —
  `_crypto_symbol_map` now derives from it too. Measured live against the real
  paper account (independently re-verified: exact match): the real listing gives
  **73** total assets, **36** USD-quoted, **32** non-stablecoin candidates
  (excluding `USDC`/`USDT`/`USDG`/`PAXG`) — matching the ticket's cited figure
  exactly; the default 0.80 floor keeps 19/32 at 5m and **0/32 at 1m** — fine-
  interval crypto is confirmed not viable on this venue. `backtest
  --min-tape-density`/`--tape-density-window`, off by default, mirrors
  `--min-adv` exactly; refuses a non-continuous `--market`. **Finding, not yet
  acted on:** `crypto10`'s own 10 symbols fail this screen 4/10 at 5m (ETH, SOL,
  DOGE, LTC) and 10/10 at 1m — the basket was picked by name recognition, not
  measured venue order flow; left unchanged since other cards may depend on its
  exact symbols. EPIC-105 is now **5/5 — complete**.
- **`--folds` walk-forward and `paper` get their own trial accounting (2026-09-01,
  ADR-0074, KAN-677):** two gaps KAN-675 left open. `sweep --folds` printed no
  deflation of its own despite being the most trial-heavy path in the bench (each
  fold sweeps the whole grid in-sample before picking a winner); `--ledger`/
  `--hypothesis` were accepted but only honored on the plain-sweep path, and passing
  them with `--folds` printed a "not yet wired" note and appended nothing.
  `WalkForwardFold`/`WalkForwardSummary` gain `in_sample_candidate_sharpes`,
  `in_sample_winner_returns`, `out_of_sample_sharpe_interval`,
  `in_sample_trial_sharpes()`, `in_sample_trial_count`, `deflated_in_sample(...)`.
  Deflates the **in-sample optimisation's own winner-selection Sharpe**, never OOS —
  ADR-0026's discipline is that each fold's OOS run happens exactly once and is
  never selected from a search, so deflating it would silently reintroduce the
  peeking bug walk-forward exists to prevent. Trial count is the honest
  `(folds x grid size)`, pooled across every completed fold — proven live: a 3-fold,
  4-combo walk-forward printed `Trials: 12 scored` and a ledger `trial_count: 12`
  (independently re-verified). Spread comes from the pooled in-sample *candidate*
  Sharpes across folds (not just the fold winners — too few numbers to estimate a
  spread from at the default 3 folds). `sweep --folds` gains `--bootstrap`/
  `--bootstrap-resamples`/`--bootstrap-seed`, bracketing each fold's own
  **out-of-sample** Sharpe with a confidence interval instead — the one number per
  fold that was genuinely observed rather than selected. Separately, `trading paper`
  gains the same `--bootstrap` trio plus `--ledger`/`--hypothesis`
  (`trial_count=1`, always — a paper session is one trial), firing on both the
  `--once` completion and the `KeyboardInterrupt`/`SessionTerminated` finalize path
  (ADR-0033/0043), since a session stopped by SIGTERM is still a real trial. No
  `engine.py` change: `PaperSession.finalize()` already returns a `BacktestResult`
  shaped like a backtest's, so `backtest --bootstrap`'s exact pattern applies
  unchanged. `RESULT_SCHEMA_VERSION` stays 1; equity byte-identical without the new
  flags. 38 new tests across three files.
- **A verdict on KAN-642, driven end to end on real data (2026-09-01):** all five
  real candidate strategies (`sma_crossover`, `momentum`, `mean_reversion`,
  `cross_sectional`, `trend_following`) run through `docs/research-playbook.md` on
  real yfinance data — pre-registered hypotheses/kill criteria, in-sample sweeps
  logged to a shared cross-invocation ledger (`research/kan642_trial_ledger.jsonl`),
  true `--folds` walk-forward OOS (using ADR-0074's new wiring), a confirm run
  (bootstrap CI, regime split, Monte Carlo, benchmark + diversified-baseline
  comparison), and pairwise portfolio-fit correlations. Full evidence and verdict:
  `docs/deployment-decision-2026-09-01.md`. **`sma_crossover` and `momentum` qualify
  to enter paper incubation next** — the only two of five clearing every
  pre-registered bar: OOS Sharpe 1.18/1.15, IS->OOS retention 99%/107% (*improved*
  OOS vs. IS — the strongest evidence against curve-fitting), cumulative deflated
  significance 1.00 at 237/238 trials (the whole research program's search, not just
  their own), paired-bootstrap win rate vs. SPY 99.9%/99.7%. Correlated with each
  other (0.773) — a book holding both gets one bet, not two. `mean_reversion` fails,
  **replicating** ADR-0071's prior underperformance finding on a wider universe (20
  names vs. 5) and longer range (16 years vs. 9) — a confirmation, not a new result.
  `trend_following` fails its standalone bar (paired win rate 35.5%) but is flagged
  as the one candidate worth a *portfolio-level* follow-up: positive in all four
  regime splits (uniquely, among all five), lowest cross-candidate correlation
  (~0.34 mean vs. the equity-only candidates) — ties to KAN-641. `cross_sectional`
  is **inconclusive, not a confirmed fail**: its OOS walk-forward could not complete
  this session — the shared machine hit genuine swap exhaustion (7.4/8GB) from
  several unrelated concurrent sessions, not primarily this work, and three
  progressively-scoped-down retries were all killed with no OOM evidence — so every
  number for this candidate is in-sample only, the exact kind of evidence ADR-0026/
  0039 exist to distrust most. **Nothing qualifies to trade real money today** — no
  candidate has forward paper evidence, which KAN-642's own draft bar requires, and
  playbook steps 9-11 were explicitly out of scope this session (EPIC-86 deferred).
  Two new tool gaps surfaced, not fixed: `trading backtest` (unlike `sweep`) has
  **no `--param`/strategy-kwarg override**, so the confirm runs above ran each
  candidate's shipped defaults rather than the OOS-tested winner; and there is still
  **no paired-bootstrap win rate against `--diversified-baseline`** (only against
  `--benchmark`) — ADR-0071's gap, independently re-hit. Recommended next step:
  pre-committed paper incubation (playbook step 9) for `sma_crossover`/`momentum`.
- **Crypto strategy research, scoped but not executed (2026-09-02, KAN-1077, EPIC-140):**
  `docs/crypto-research-pass-2026-09-02.md` answers the research-playbook's step 1-2
  questions for a crypto-side KAN-642 *before* any command runs, mirroring
  `deployment-decision-2026-09-01.md`'s own discipline. Decisions: `--source alpaca`
  only (`yfinance` has no crypto; `SyntheticAdapter` is GBM-only, fine for a plumbing
  smoke test, never for a hypothesis-confirming number); `crypto10` at `--interval 1d`
  (sidesteps ADR-0073's 5m/1m tape-density failures rather than screening around
  them, and matches the equity pass's own daily interval for an apples-to-apples
  comparison); proceed on `CostConfig.crypto()`'s shared 5.0 bps slippage default
  despite ADR-0061's n=11/non-independent sample, with the caveat repeated in every
  result table rather than gating the research on a cost number this bench cannot
  yet tighten. Two operational rules for whoever executes it: never concurrent with
  an EPIC-139 live equity paper session (same Alpaca account), and `nice`/`ionice`
  plus a `free -h`/`uptime` check before every heavy step (this machine hit swap
  exhaustion during KAN-642's own `cross_sectional` walk-forward). Execution is
  KAN-1079 (8 points), explicitly deferred by this scoping session for machine-time
  reasons — a first cheap sub-step (KAN-1078) has since run; see below.
- **Paper incubation for `sma_crossover`/`momentum`, pre-registered but not yet run
  (2026-09-02, KAN-1076, EPIC-139):** `docs/paper-incubation-2026-09-02.md` commits
  the plan for two future live sessions before either runs — the same
  pre-registration discipline as the crypto scoping doc above. `sma_crossover` and
  `momentum` are the only two of KAN-642's five candidates that qualified (see the
  verdict bullet above); they run as **two separate, sequential** sessions, never
  concurrently, both operationally (one Alpaca account) and statistically (0.773
  correlation — conflating their order flow would attribute every fill to "the
  combined book," not to either strategy). Both sessions: `@blue20 --interval 5m`
  (the only combination ADR-0052 measured reliably clearing `MIN_PAIRED_FILLS = 30`
  in one session), `--divergence --bootstrap --ledger
  research/kan642_trial_ledger.jsonl --hypothesis "..."` (the same cross-invocation
  ledger the whole KAN-642 line has used, so cumulative deflation keeps accruing),
  one full trading day each. Kill criteria fixed in advance: **>10 bps** adverse
  divergence at n≥30 paired fills is a hard stop (5-10 bps flagged but continues,
  mirroring `monday-divergence-run.md`'s reading bands); the drawdown kill switch
  actually latching during a single supervised day is a stop-and-investigate signal
  (both candidates show exactly one halt in 16 backtested years each); a contaminated
  first order (`submitted_ts` before warmup-complete) means the ADR-0042 guard
  regressed. `<30` paired fills in a session is not a conclusion — a second session
  for that strategy is required, decided now rather than rationalized later.
- **Launcher bug found and fixed before the first incubation session
  (2026-09-09, KAN-1076-adjacent):** preparing to actually launch the session above,
  `scripts/paper_session.sh`'s `build_cmd` split the operator-supplied
  `PAPER_EXTRA_ARGS` with `read -r -a`, which splits on whitespace but performs no
  shell quote-removal — so the multi-word `--hypothesis "..."` value the incubation
  doc's §6/§7 instructs operators to pass this way tore into stray tokens with
  literal quote characters glued onto the first and last words, which a Click-based
  CLI would either reject as unexpected extra arguments or silently truncate. Fixed
  by re-parsing with `eval "extra=($PAPER_EXTRA_ARGS)"` (real shell quote-removal;
  safe here because the variable is always operator-supplied, never externally
  controlled), plus a "sourced vs executed" dispatch guard so a test can reach
  `build_cmd` directly. 12 new fast tests, reproduced failing against the old code
  and passing against the fix before landing.
- **Does Alpaca's daily crypto tape have holes too? (2026-09-09, KAN-1078, EPIC-140):**
  ADR-0073 measured 5m/1m tape-density failures on `crypto10` but nobody had checked
  `--interval 1d`, the interval KAN-1079's research pass actually plans to use.
  Measured directly (`docs/crypto-daily-tape-density-2026-09-09.md`,
  `scripts/crypto_daily_tape_density.py`): **no, not the same problem** — 7 of 10
  `crypto10` symbols come back ~100% complete at daily granularity (bars aggregate
  over whatever sub-daily gaps existed within a day), and `AAVE/USD`/`AVAX/USD`'s
  apparently-low coverage over the full window is a pure late-listing artifact
  (100.1% complete since their own first bar). **`SOL/USD` is a genuine, confirmed
  hole**: listed since the window start same as `BTC`/`ETH`, yet missing 417 of
  2,076 expected daily bars (79.9% coverage) — independently cross-validating
  `universe.py`'s own pre-existing SOL comment (1,634/2,052 = 79.63%, a different,
  earlier, shorter measurement) to within 0.3 points. Recommendation for KAN-1079:
  run `crypto10` at `1d` as scoped, but flag `SOL/USD`'s ~20% gap rate explicitly in
  every result table rather than silently trusting a lookback/rebalance calculation
  that assumes a bar exists at every expected step. Not an ADR — a measurement, no
  behavior changed.
- **Crypto strategy research pass, stage 1 of KAN-1079 (2026-09-09, EPIC-140):**
  the first real execution of `docs/crypto-research-pass-2026-09-02.md`'s scoped
  plan, deliberately bounded (a live equity paper session for a different epic was
  about to launch on the same Alpaca account) — see
  `docs/crypto-research-pass-results-2026-09-09.md`. IS/OOS frozen at
  2021-01-01..2025-07-31 / 2025-08-01..2026-09-08 (OOS untouched this session).
  Cheap kill test (playbook step 3), all four in-scope candidates on `crypto10`
  `--interval 1d --market crypto` real Alpaca data, `SOL/USD`'s known ~20% daily
  gap (KAN-1078, above) carried as a caveat throughout: `sma_crossover` clears
  cleanly (Sharpe 1.13, +615.88%, +508pp vs. BTC/USD); `momentum` clears more
  modestly (Sharpe 0.68, +55pp vs. benchmark, info ratio 0.03); `mean_reversion`
  is a borderline pass with a **negative** info ratio (-0.39, -51.76pp vs.
  benchmark) — flagged as the weakest of the three but not killed by the letter of
  the step-3 criteria, its step-4 disposition left open; `cross_sectional` is
  **killed at step 3 on structural underpowering** (11.2 trades/param, `sweep`'s
  own warning fires — `crypto10`'s 10-symbol universe cannot support the default
  `top_k=8`, and `trading backtest` has no `--param` override to shrink it,
  mirroring the exact tooling gap the equity KAN-642 verdict already named). Step
  4 sweeps run for the two clear candidates (small grids, no bar cache to hit
  repeatedly): `sma_crossover` (12 combos, winner `fast=5,slow=30`, deflated
  P=0.92) and `momentum` (4 combos, winner `lookback=20`, deflated P=0.89) — both
  **below the 0.95 significance bar**, reported honestly rather than smoothed
  over. New `research/crypto_research_ledger.jsonl`, kept **separate** from the
  equity line's `kan642_trial_ledger.jsonl` (reasoned as a genuinely different
  population for ADR-0039/0062 deflation purposes, not merely a different
  project). Every command finished in 5-42s against real Alpaca — far faster than
  the scoping doc's worst-case fears about the zero-cache path — so the session
  stopped early by choice (43 minutes ahead of its own deadline), not under
  pressure. **Explicitly a partial/stage-1 result**: steps 5-8 (true `--folds` OOS,
  robustness battery, cumulative-ledger deflation, portfolio fit) were not
  attempted for any candidate, deliberately, per this session's own "do not rush
  a walk-forward to beat a clock" instruction — a follow-up session's job.
- **Stage 1's promising crypto in-sample numbers collapse out-of-sample — both
  candidates killed (2026-09-13, stage 2 of KAN-1079, EPIC-140):** the true
  `--folds` walk-forward (playbook step 5) for `sma_crossover` and `momentum` on
  `crypto10` (3 anchored folds, 2021-01-01..2026-09-12) — see
  `docs/crypto-research-pass-results-2026-09-13.md`. **Both fail decisively**:
  `sma_crossover` mean OOS Sharpe **+0.08** (IS +1.36, retained **6%**),
  `momentum` **+0.22** (IS +1.57, retained **14%**) — both far below the
  pre-registered 50% retention / 0.3 Sharpe kill bars, and every fold's own
  bootstrap CI straddles zero. **The opposite of the equivalent equity pass**,
  which found the same two candidates retaining 99%/107% (OOS *improving*) —
  exactly the asymmetry a true walk-forward exists to catch, not a tooling
  defect. Corroborating signal: both in-sample searches picked their grid's
  fastest-reacting parameter (`slow=20`, `lookback=10`, both grid minimums) in
  **every** fold, consistent with fitting short-horizon noise rather than a
  stable mechanism. Two honest readings, not mutually exclusive: the drafted
  crypto-native mechanism (retail narrative-chasing) may simply not hold on this
  venue at daily granularity, **or** 5.7 years of crypto history (vs. equities'
  16) doesn't yet span enough independent regimes to trust a null result either
  — this session's data cannot distinguish which. Steps 6-8 not attempted
  (correctly) — they apply only to survivors, and neither candidate survived.
  `mean_reversion`/`cross_sectional` untouched (stage-1 dispositions stand);
  `trend_following` still out of scope.
- **`mean_reversion` also killed at true walk-forward, closing out KAN-1079
  (2026-09-13, stage 3, EPIC-140):** stage 1 had explicitly left `mean_reversion`'s
  disposition open — a borderline cheap-kill pass (Sharpe 0.47) already carrying a
  **negative** info ratio (-0.39) vs. `BTC/USD`, with its step-4 sweep skipped on
  time-budget grounds. This session ran it: a 9-combo in-sample sweep
  (`period=10,14,20 × oversold=20,30,40`, winner = the shipped defaults, deflated
  P=0.68 — the weakest step-4 result of the three time-series candidates), then a
  3-fold anchored `--folds` walk-forward over the same grid — see
  `docs/crypto-research-pass-results-2026-09-13-mean-reversion.md`. **Fails
  decisively, worse than stage 2's candidates**: mean OOS Sharpe **-0.09** (IS
  +0.64, retention **-14%** — the OOS mean is outright negative), 0/3 folds
  profitable OOS, every fold's bootstrap CI straddles zero. Unlike `sma_crossover`/
  `momentum` (strong in-sample signal that collapsed), `mean_reversion`'s in-sample
  signal was already the weakest of the three before any OOS step ran — this is a
  third, independent confirmation of a weak signal rather than a surprise reversal.
  **All four in-scope crypto candidates from the scoping doc now have a
  disposition**: `sma_crossover`/`momentum`/`mean_reversion` killed at true
  walk-forward, `cross_sectional` killed at the cheap-kill step on structural
  underpowering (stage 1). **Nothing qualifies for crypto paper incubation
  today.** KAN-1079 (8 pts) is closed. Follow-ups left open, untouched: KAN-1074
  (a broader crypto universe, to re-open `cross_sectional`) and KAN-1075 (a
  sizing dust-rounding bug that can block a crypto long-or-cash exit).
- **`sma_crossover`'s paper incubation ran its full trading day — and then the
  machine crashed (2026-09-09 → discovered 2026-09-13, KAN-1076, EPIC-139):**
  the first of the two pre-registered incubation sessions
  (`docs/paper-incubation-2026-09-02.md`) launched normally and traded correctly
  the whole regular session — see
  `docs/paper-incubation-sma-crossover-results-2026-09-13.md` for the full
  investigation. **All four kill criteria clear, cleanly:** 71 paired fills
  (>> `MIN_PAIRED_FILLS = 30`), mean realized-vs-modelled slippage **−5.59 bps**
  (realized *better* than the 5.0 bps model — the same conservative direction
  ADR-0052 found originally), no halt, no contamination, no duplicate-order
  problem. **Separately, the host machine (WSL2) crashed or was suspended
  overnight**, unrelated to the trading logic — `PaperSession.finalize()` never
  ran (`result.json`/`equity_curve.csv` absent, exactly ADR-0048's documented
  "crashed session" case; `fill_divergence.csv` survived intact by that same
  ADR's durability design, and is what the kill-criteria analysis above is built
  on). Alpaca's own order history — not local logs — proved the trading day
  itself was not truncated by the crash: normal activity ran the full session,
  a few end-of-day exits parked overnight (ADR-0036) and filled automatically at
  the next open, and nothing traded after that. On return, the account held 6
  unmanaged positions with no working orders; flattening SELLs were submitted by
  hand (with the user's explicit confirmation) via `RealAlpacaClient` directly,
  parked pending the next market open, **not yet confirmed complete** as of this
  writing. This incident is concrete evidence for two existing backlog cards:
  **KAN-686** (process supervision/restart-on-crash, EPIC-86) and **KAN-829**
  (`make paper-flatten`, EPIC-78, now in progress). `momentum`'s still-pending
  second session should run on infrastructure less
  prone to sleep/reboot, or wait for KAN-686.
- **A reproducible container image for unattended paper trading (2026-09-13,
  KAN-683, EPIC-86):** a multi-stage `Dockerfile` (builder resolves the venv via
  `uv sync --frozen --extra alpaca`, never `--extra dashboard`; runtime copies
  only `.venv` + `src`, runs as a non-root `trading` user) plus a `.dockerignore`
  that keeps `.env` physically out of the build context — gitleaks scans git
  history but not image layers, a separate exposure path this closes structurally
  rather than by policy. `ENTRYPOINT ["trading"]` / `CMD ["--help"]`: no
  hardcoded subcommand, so KAN-686's future supervisor or a plain `docker run
  ... paper --broker alpaca --live ...` both work unmodified. `/app/results` is a
  declared `VOLUME` for KAN-685 to mount over. Verified: `docker build` succeeds;
  a synthetic `backtest` and a `paper --once` session both ran correctly inside
  the container with `--network none` and no credentials, writing artifacts to a
  mounted volume; `docker history` plus a full extraction of every layer
  (~15,900 files) grepped clean for `.env*`/credential assignments — no secrets
  in any layer. Still open in EPIC-86: KAN-684 (credential delivery), KAN-685
  (persist artifacts across restarts, needs KAN-680 first), KAN-686 (crash
  supervision — its prerequisites KAN-669/671 are already done), KAN-687 (market-
  calendar-aware sleep), KAN-688 (VPS provisioning — on hold, owner's choice),
  KAN-689 (CI-gated deploy, deliberately last/lowest priority in the epic).
- **A live view of a running paper session (2026-09-13, ADR-0075, KAN-712):**
  the existing dashboard (ADR-0023) only ever reads a finished `result.json`
  (written once, at `finalize()`), so it could not show a session while it ran.
  `trading.dashboard.live_payload` reads a live session's three durable, growing
  artifacts instead — `paper_state.json`, `paper_session.log`,
  `fill_divergence.csv` (when `--divergence` was passed) — and degrades to
  `None`/empty on any file that is missing or momentarily mid-write rather than
  raising. **Read-only over the artifact files, and nothing else**: this module
  never imports `trading.engine`/`PaperSession`, opens no socket, and reaches
  into no running process, so a dashboard bug is structurally incapable of
  touching a live run. The equity curve is reconstructed from the log (the only
  artifact that accumulates history — `paper_state.json` is overwritten each
  bar), reusing `payload.py`'s existing chart-geometry functions verbatim.
  `trading.dashboard.live_view.render_live_html` is a self-polling page (reuses
  `static_export`'s CSS, polls `GET /api/live` every 5s); `server.py` gains a
  second, independent FastAPI app (`create_live_app`/`serve_live`) rather than
  bolting live routes onto the finished-run one, since the two modes need
  different startup behavior (the live app must work before a session has
  written anything at all). CLI: `trading dashboard --serve --live-dir DIR`,
  refused under `--static` (exit 2 — a live view has nothing to export
  statically). No change to `_persist_state`, `_format_bar`, `DivergenceJournal`,
  `engine.py`, or `result.json`'s schema. Verified against a real
  `paper --once --source synthetic --divergence` session's actual output
  directory, and by serving it over HTTP and hitting `GET /` / `GET /api/live`
  with `curl`.
- **NOT yet built:** tick frequency and other asset classes (each its own ADR).
  Real Alpaca paper/live-quote runs need `uv sync --extra alpaca` plus
  `ALPACA_API_KEY` / `ALPACA_SECRET_KEY` in the environment (see `.env.example`);
  the dashboard server needs the `dashboard` extra (`uv sync --extra dashboard`).
  Also open: **per-bar rolling liquidity** (KAN-633 — the ADV screen, and the
  KAN-861 liquidity-cost tiering, are both point-in-time, judged once before the
  run; a symbol whose liquidity dries up mid-run keeps its screen/tier decision,
  and fixing it needs an engine-level mutable universe). The cost-sensitivity
  sweep (KAN-618) and turnover/cost-budget check (KAN-860) that used to be listed
  here as gaps are now both built — see the two bullets above.

  The **paper-vs-simulated fill divergence report** is built (ADR-0038) and now has
  **60 equity paired fills** (ADR-0052: 0.51 bps realized against 5.00 modelled,
  conservative on mega-caps), **11 equity paired fills on the S&P 500's thinnest
  decile** (ADR-0063, KAN-861: mean +4.23 bps / median +5.06 bps — close to the
  model, confirming cost is a function of liquidity rather than asset class), and
  **11 crypto ones pointing the other way** (ADR-0061: +13.02 bps, optimistic —
  below `MIN_PAIRED_FILLS = 30` and 8 of the 11 share one market instant, so this
  is a direction, not a level). `CostConfig.symbol_slippage_bps` (ADR-0063) now
  lets a backtest charge a lower, ADV-tiered rate to genuinely liquid names
  (`backtest --liquidity-tier-adv`, off by default) rather than pricing the whole
  S&P 500 like a mega-cap; the mega-cap tier rate (2.0 bps) is deliberately **not**
  set to the measured 0.51 bps, for the same re-tuning caution ADR-0052 already
  applies. The crypto **fee** is measured too, separately from slippage (ADR-0061:
  22.0000 bps exact against the published tier-2 schedule) — but only by
  position-delta arithmetic; the divergence report itself still **cannot see it**
  (every statistic there is a ratio of prices, and the fee is taken out of the
  received quantity). That report's `result.json` block and dashboard panel are
  still unbuilt (additive; `divergence_rows` already emits the flat shape), and a
  divergence run dense enough to clear 30 *independent* crypto fills (KAN-863
  tracks the reference-staleness half of that gap) is still open.

  Both ADR-0039 gaps this doc used to record here are now closed (ADR-0074,
  KAN-677): `paper` has `--bootstrap`/`--ledger`/`--hypothesis`, and `--folds`
  walk-forward has its own pooled cross-fold deflation and ledger wiring. Robustness
  tooling is further along than `docs/research-playbook.md` (KAN-862) assumed at the
  time it was written: **parameter-stability/heatmap output** from a sweep
  (`sweep --stability`, ADR-0065), **regime-split metrics** (`backtest --regimes`,
  ADR-0066), and **Monte Carlo path shuffling** (`backtest --monte-carlo`,
  ADR-0067) are all built the same day as the playbook — the playbook's own
  "not yet built" table is the thing to re-check, not this paragraph alone.

If code and prose disagree, the code wins — update the prose.

- **A ten-card hardening batch, landed in one day (2026-11-12, PRs #122–#131):** gaps this
  log had recorded against itself, each closed by its own PR with a failing test first and a
  mutation check. **Vol-target basis** (ADR-0078): `Guardrails` takes `periods_per_year`
  instead of a hard-coded 252, so `--market crypto --target-vol` no longer allows ~20.4% more
  gross; a US-equity *intraday* `--target-vol` run now also annualizes on its own interval
  (previously wrong the same way as ADR-0059's sweep bug); daily equity byte-identical.
  **`gen-data --market`** writes 24/7 bars; it also refuses `/` or `\` in a symbol (a real
  crypto symbol like `BTC/USD` would have become a subdirectory and crashed). **yfinance
  share-class tickers** (ADR-0080): `BRK.B` → `BRK-B` at the adapter boundary only (cache key,
  `Bar.symbol` and absence reports keep the typed name); a plain 404 for a still-listed name
  is **deliberately still read as absence** — it cannot be told from a late listing without a
  live lookup, which belongs in the nightly `network` layer. **SIGHUP** now takes the same
  finalizing exit as SIGTERM, proved with a real signal to a real subprocess. **`backtest
  --param`** reuses sweep's parser, so a confirm run can use the tested winner; parity with a
  single-combo `sweep` is asserted. **`PaperSession.stop`** records *why* a session ended
  (ADR-0083; silence tolerance, bar/poll limit, replay complete, interrupted, terminated),
  surfaced on stdout, the log and `result.json`; a crash or `kill -9` still records nothing.
  **Paired win rate vs the diversified baseline** (ADR-0084), under `--bootstrap`.
  **Primed-history warning** (KAN-702): strategies declare `min_history_bars`; a live session
  warns once if priming left it short, never blocks. **Divergence in `result.json`** (ADR-0086)
  plus a static-dashboard panel, key omitted unless `--divergence`. `RESULT_SCHEMA_VERSION`
  stays **1**. **Also recorded:** `tests/unit/test_cli_signals.py::TestSigtermFinalizes::
  test_the_session_log_kept_the_warmup_record` is flaky under heavy machine load (observed
  failing on an unmodified base commit; passes in isolation and in CI) — root cause found
  2026-11-12: `announce_warmup` echoed to stdout before writing `paper_session.log`, so a
  SIGTERM sent on seeing `Warmup:` could finalize before the log record existed. Fixed by
  writing the log first (PR #133). Not yet built: the live-view divergence panel has no verdict
  wording or fee caveat (the static export does).
- **A manual defined-risk plan for a post-IPO fade (2026-11-12, ADR-0076/0077, PR #121):**
  `docs/anthropic-ipo/` pre-registers rules for one manual bear-put-spread trade (max loss
  $500, no-trade is a valid result) on the thesis that hyped tech IPOs fade. The bench has
  **no options support** (ADR-0011) and cannot test it; `research/ipo-fade/ipo_comps.py`
  measures 21 US IPOs from the day-2 close (first day options trade): down at +20 trading days
  in 16/21 (median -11.7%), **not stronger for bigger pops**, with violent right tails (CRWV
  +326%, CRCL +90%). Offer prices are unverified and the set is hindsight-picked. Alpaca paper
  keys have options Level 3; whether a funded **live** account exists is an open owner to-do.
- **A full exit sells exactly what is held (2026-12-12, ADR-0087, ALG-89):** `sizing` rounded a
  full-exit target to 6 decimals, which could push a 9-decimal crypto holding's SELL past what
  was held; the simulated broker refused it as an oversell and the strategy silently stayed
  long (the live broker already trimmed it). A target of 0 on a held position now sells
  exactly the holding, including a sub-dust residue. Float noise keeps equity on the old path;
  equity artifacts hashed byte-identical on four strategies. Also this day: a lockfile bump
  (filelock, soupsieve, pillow) cleared the `security` check that was failing every PR, and
  the crypto research pass 2 scope was pre-registered (`docs/crypto-research-pass-2-scope-2026-12-09.md`).
- **Broker reads survive a network blip (2026-12-12, ADR-0088, ALG-96):** `AlpacaBroker`'s
  `get_account` / `list_positions` / `get_order` retry an `OSError` three times (1s, 2s, 4s)
  before propagating. `submit_order` is deliberately not retried (a reset may mean the order was
  placed), so a transient submit failure can still end a session: the remaining gap.
- **`paper --param` (2026-12-12, ALG-62):** `paper` takes the same repeatable, single-valued
  `--param name=value` as `backtest`, through the same parser, so a live session can run a sweep
  winner's parameters (e.g. `cross_sectional`'s `rebalance_days`, which could not be lowered live).
  Recorded as `strategy_params` in `result.json`, omitted when no `--param` is given.
- **Two silent traps closed (2026-12-12, ALG-45, ALG-60):** `backtest` now warns before a
  differently-named `--out` overwrites a `result.json` already in that directory (`--out` names
  only the CSV; the file stays `result.json` because the dashboard and ~20 tests rely on it, and
  a rename was tried and reverted for that reason), and its help says so. A tests/conftest.py guard
  makes `pytest <integration file>` fail with the right incantation instead of passing with 0
  tests collected.
- **Warmup recorded in `result.json` (2026-12-12, ALG-64):** a `--live` session's result now has
  an additive `warmup` block (`bars`, and `first`/`last` when any were primed), so a reader can
  tell whether the first trades had a full indicator window. Omitted for backtests and `--once`,
  bytes unchanged; `RESULT_SCHEMA_VERSION` stays 1. **Not built:** a dashboard panel for it.
- **Host for the paper trader is the owner's always-on PC, not a VPS (2026-12-12, ALG-53):**
  `docs/pc-host.md` records the machine's state (GNOME idle-suspend off and linger on, but the
  sleep targets are not masked), the one-time sudo command to mask them, a credentials-file
  convention, and a **draft, deliberately not enabled** systemd unit. Auto-restart stays blocked on
  ALG-51/ALG-50 (process-local duplicate guard; unverified `paper_state.json` resume).

## 2026-12-14 — Dopbase for paper credentials (ALG-53)

`PAPER_DOPBASE_ENV=<project>/<env>` (Makefile + `scripts/paper_session.sh`) wraps the
session as `dopbase run <ref> -- uv run …` inside the tmux/setsid launch, since tmux does
not inherit the caller's env. Measured: `dopbase run` execs its child, so `paper-stop`'s
SIGTERM reaches it unchanged. Preflight and flatten take the same wrapper. Default
(unset) command is unchanged. `docs/pc-host.md` credentials section now describes Dopbase.

## 2026-12-14 — `paper --once` tolerates an absent symbol (ALG-33)

The `--once` replay fetched with a bare dict comprehension, so one failing symbol killed
the whole replay. It now uses `engine.load_series` (ADR-0032): absences are named on
stderr, an all-absent universe exits 2 with a clean error, and stdout/artifacts are
unchanged when every symbol has data. Test fails without the fix.

## 2026-12-14 — Property-based tests for portfolio accounting (ALG-29)

Added `hypothesis` (dev group only) and `tests/unit/test_portfolio_properties.py`: over
random fill sequences, no position goes short, oversells raise, the cash ledger balances
(start − net purchases − fees), equity = cash + marked positions, and a buy-then-flatten
round trip costs exactly the fees. Verified red by removing the commission deduction.

## 2026-12-14 — Coverage measurement wired (ALG-28)

`make coverage` runs the fast layer with `--cov=trading` and fails under a 90% floor.
Measured baseline: 95% (5828 statements, 313 missed). Deliberately not a CI gate: the
floor is a tripwire for local runs, and a coverage number does not say the tests assert
anything. pytest-cov stays in the dev group, now used.

## 2026-12-14 — `rejections` on the Broker protocol (ALG-35)

`Broker.rejections -> list[tuple[Order, str]]` is now part of the protocol, so a broker
storing another shape (the PR #37 bug: `(str, str)`) is a mypy error, not a late
`AttributeError`. `Engine` reads it directly instead of through `getattr`;
`ShadowBroker.rejections` passes the live list through. Removed the one test whose fake
broker deliberately lacked `rejections` (no longer a valid Broker). Remaining
`getattr(self._guardrails, ...)` reads (halt_reason, last_reason) are untouched: guardrails
have no protocol yet.

## 2026-12-14 — `crypto_wide` basket (ALG-88)

Read the venue (73 assets; 36 USD-quoted, tradable and fractionable) and ran the daily
tape-density check on all 36 with the paper keys from Dopbase (read-only, market data).
`@crypto_wide` = 17 pairs: daily coverage since first bar >= 0.95, first bar on or before
2023-08-31, no stablecoin/PAXG. SOL fails (0.81 of days present) though it is in
`crypto10`. The 5m-screen's 19 names were the wrong gate for a 1d pass. 14 names (first bar 2024-2026) are too
young for this pool (XRP, PEPE, TRUMP, SKY, ADA, ...); they are H4 candidates. Upper bound on an
upper bound, as `crypto10` is.

## 2026-12-14 — Code health: remove dead `summarize_monte_carlo`

`report.summarize_monte_carlo` had no caller in `src/`, `tests/` or docs (vulture at 60%
confidence, then grepped): deleted. The other vulture hits are typer commands, test
fakes, and fee helpers that tests exercise; left alone.

## 2026-12-14 — Docs: point CLAUDE.md and .env.example at Dopbase

The credential path changed in #142; the agent brief and `.env.example` still described
only the `.env` route. Both now name Dopbase first and keep the file route as a fallback.

## 2026-12-14 — Sizer nets in-flight quantity (ADR-0089, ALG-43)

`Broker.in_flight(symbol)` plus `size(..., in_flight)`: a parked order no longer makes the
sizer regenerate it each bar; sells are capped at held. Backtest artifacts byte-identical
(3 strategies, hashed before/after). The e2e parked-order test now expects 0 rejections;
the broker-level duplicate guard (ADR-0036) is kept and tested directly.

## 2026-12-21 — Sleep through the close (ADR-0090, ALG-52)

`trading paper --live --broker alpaca --sleep-through-close` (opt-in): after two
consecutive quiet polls while Alpaca's clock says the venue is shut, `PaperSession`
sleeps until the next open and resets the silence count, so one session spans nights and
weekends. An open venue with no bars still stops on silence; a failing clock read falls
back to polling. Fake-clock tests cover the policy (verified red when the two-poll guard
is removed); the SDK read is unexercised until an overnight supervised session.

## 2026-12-21 — Supervised restart (ADR-0091, ALG-51)

`deploy/systemd/trading-paper.service` + `paper_session.sh run`: crash restarts (60s, 3 per
hour), exit 0 and exit 2 do not. `AlpacaBroker` adopts the venue's working orders at
construction so a restarted session does not resend them (verified red with the adoption call
removed). Restart semantics proven with transient systemd units: exit 0 -> 1 start, exit 2 -> 1,
exit 1 -> 3 then stopped. The unit has not been enabled; the live session still runs under tmux.
Known gap: the drawdown halt latch resets on restart.

## 2026-12-21 — Live view follows restarts (ALG-51 follow-up)

`trading dashboard --serve --live-dir results/paper` (the out root holding `.last-launch`) now
resolves the newest run on every request, so a supervised restart's fresh `--out` no longer
strands the view. A plain session dir still works as before.

## 2026-12-23 — Live dashboard themes (ALG-100)

The live view moves to the recorder design's tokens (`dashboard/live_theme.py`), in light and
dark. It follows the OS until the viewer picks System, Light or Dark; the pick is stored in
`localStorage` and applied in `<head>` before paint. A unit test keeps every text pair at WCAG AA
in both themes. Checked in a browser: toggle switches the page and chart, survives reload, console
clean. Fonts (Archivo, Martian Mono) load from Google Fonts with system fallbacks; the finished-run
export keeps its own stylesheet.

## 2026-12-23 — Info popover for the live dashboard (ALG-101)

`dashboard/live_components.py`: an (i) button (and a dotted-underline label variant) whose text
opens on hover, focus or tap, closes on Escape (WCAG 1.4.13) and an outside click, and flips to stay
inside the viewport. `surface_sentences()` lists sentences left on the page once popovers are
removed, so a test can fail on a caption. It sees only server-rendered markup; panel text built in
JS is covered by the browser pass (ALG-111). Checked in a browser at 1360 and 375 px, both themes.

## 2026-12-23 — Dashboard header and session tab (ALG-102)

Live payload gains `meta` (market, strategy, interval, cap, pid, start time) read from the
launcher's `launch.cmd` / `launch.env`; absent files give `None`s. The page is now "Paper desk"
with a session tab (market, `strategy · interval`, state word with glyph); the run folder sits in a
hover tip. The poll skips a re-render when the payload is unchanged, so an open popover is not torn
down every 5 s. Bug caught in the browser: helper functions were defined after the first render;
a test now pins the order.

## 2026-12-23 — Equity strip chart and readout (ALG-103)

The live page's headline is now the recorder trace (`dashboard/live_chart.py`): graph-paper
background, dashed start line, ringed pen dot on the latest bar, a lane under the plot marking bars
that traded, and a readout column (equity, change since the first bar, invested, cash, fills, bars;
each explained behind a hover label). The payload gains `series` (per-bar equity and buy/sell
counts), `bars`, `primed_bars` and the divergence `filled_count`. The y axis is fitted to the data
with round ticks. The old `chart` geometry stays in the payload for now; nothing on the page uses it.

## 2026-12-23 — Holdings bars and slippage dot plot (ALG-104)

`dashboard/live_panels.py`. Holdings: a bar per name, full bar = the per-name cap read from the
launcher's `--max-position`; weights are at average cost (the state file has no mark price), so a
name averaged down can read above the cap, and the bar is not flagged for it. Slippage: one dot per
fill (last 12) against the divergence model's mean bps, mean realized in the header; "Not tracked"
without `--divergence`. The payload gains `fills` (per-fill rows from `fill_divergence.csv`), which
the fills table (ALG-105) reuses. Replaces the old positions table and divergence tiles.

## 2026-12-23 — Fills table and decisions log (ALG-105)

Fills: newest first from `fill_divergence.csv` (Time, Symbol, Side, Qty, Fill, Quote, Slip bps;
a rejected order shows its outcome in the Fill column), scrolling inside the panel with a sticky
header; "Not tracked" without `--divergence`. Decisions: the payload now carries `decisions`
(newest first, `decision_text()`): "Bought BTC, DOGE", "Clamped LINK (position cap 1%)",
"Rejected buy CAT (gross exposure cap 100%)", "Halted: new entries blocked", else "Hold". Clamps and
rejections are never omitted. Two bugs caught in the browser: a helper constant deleted by my own
edit (blank tab), and ISO timestamps rendering as 00:00.

## 2026-12-23 — Session health in the live payload (ALG-106)

`dashboard/live_health.py` adds `health` to the payload: process (pid and `/proc`, guarded against
pid reuse), bars (last bar, seconds to the next, flowing / late / stale; an equity session is
"asleep" outside 09:30-16:00 ET weekdays), halt (drawdown from the series peak against the
`--max-drawdown` limit, default 20%), rejections (guardrail and venue), restarts (runs of the same
market started today beyond the first) and cost (mean realized against the model, `unknown` below
the minimum sample). Each carries a `level` (ok / watch / bad / unknown); a dead or stale session
turns the data lamps `unknown` rather than leaving last bar's "ok" on screen. Run against the
finished crypto session it reads process down, bars stale. Limits: needs the dashboard on the
session's host; holidays read as late, not asleep.

## 2026-12-23 — Annunciator lamp panel (ALG-107)

Six lamps (Process, Bars, Halt, Rejections, Restarts, Cost) above the chart, each with a colour, a
glyph (● ▲ ■ ◐) and a word, so colour is never the only signal; a frozen run's data lamps read
`Unknown`. `build_lamps()` decides every word and detail in Python (the design's crashed, halted
and gave-up states are unit-tested fixtures); the page only draws them, and the session tab now
reads Stopped / Halted / Asleep from the same health facts. Only "a restart clears it" (on a
latched halt) stays on the surface as text; everything else is behind each lamp's (i). The unit's
"gave up" (three starts in an hour) shows as Process Down plus a Restarts watch: today's count is a
day-level number, not the unit's one-hour window.

## 2026-12-23 — Several sessions on one dashboard (ALG-108)

Pointed at `results/paper`, the dashboard (`dashboard/live_sessions.py`) finds every run folder,
keeps the newest of each market as a tab (Ch 1 · Crypto, Ch 2 · US equity, each with its own state
word) and lists the rest under Finished runs. `?session=<market>`, `?run=<folder>` and `?runs=1`
select; the page polls with the same query, so a tab is a shareable URL; a `run` that is not a
plain child folder is ignored. An older run opens as Finished with no lamps. A single run dir (no
child runs) behaves exactly as before. First look at the real out root showed the equity session
from 12-21 still alive and asleep, 170 fills, equity $97,682 (-0.98%), 9 guardrail rejections.
The integration test for the routes needs httpx and runs in CI only.

## 2026-12-23 — Restart marks on the equity chart (ALG-109)

A supervised run that follows another of the same market (both launched by the unit, the earlier
run's last bar within 2 h of the later run's start) is chained: one trace across the new run
folder, a dashed amber line and notch where it restarted, hover text "Restarted HH:MM UTC".
Unsupervised (tmux) starts and long gaps do not chain, since nothing says they were a restart.
Not done: the exit status in the tooltip, because no artifact records it (systemd holds it; the
page stays read-only over files). Only the chart is chained; fills, holdings and counters are the
current run's. The real crypto runs here cannot show a mark (the earlier ones wrote no bar), so
it was checked on a synthetic two-run fixture. Also: a data-URI favicon, so the console is clean.

## 2026-12-23 — Dashboard as an always-on user service (ALG-110)

`deploy/systemd/trading-dashboard.service`: loopback-only (127.0.0.1:8000), pointed at
`results/paper`, runs `.venv/bin/trading` directly so it never syncs the venv under a live
session, `Restart=on-failure`. Installed and enabled on this machine (lingering is on): it
answered 200, and after a SIGKILL of its process systemd brought it back in about 5 s on a new
pid. The hand-started dashboard that held port 8000 was stopped first. `docs/pc-host.md` has the
install steps. Liveness lamps read `/proc`, so it must run on the sessions' host.

## 2026-12-23 — Dashboard browser pass (ALG-111)

Playwright at 375, 768 and 1360 px, light and dark, on the session view of the real out root:
console clean, no horizontal page scroll, 12 (i) buttons all labelled, no unlabeled button, no
transitions or animations (so reduced motion has nothing to stop), tab order follows the page,
focus ring 3 px, an (i) opens on focus and Escape closes it. Found and fixed: popovers could run
off the screen edge (the left/right flip fit neither side for a button mid-screen; now shifted
into the viewport), and at 375 px the charts shrank to unreadable text (now a minimum width inside
a horizontal scroll). Not done: a visual regression suite; this was a one-off manual pass.

## 2026-12-23 — Waking from sleep primes the missed bars as history (ALG-112)

Found by reading the first live equity session: on waking at the open it traded pre-open bars.
`PaperSession` now sets a cutoff when it sleeps; bars stamped before it are primed as history
(`prime_history`), logged as "woke at the open: N bar(s) completed while shut primed as history",
and trading resumes with the first bar at or after the open. Failing test first (the strategy saw
the pre-open bars), then green. A session that never sleeps (crypto) is untouched. The running
equity session predates the fix and only gets it on a restart, which was not done.

## 2026-12-24 — Crypto pass 2: H1 killed, H3 closes intraday (ALG-98, in progress)

H1 (price above one SMA, BTC+ETH, 1d) fails the frozen walk-forward criteria: mean OOS Sharpe
-0.12, retention -32%, deflated skill 0.40. A fixed slow=50 beat buy-and-hold over the pooled OOS
span with guardrails off (+224% vs +149%, drawdown 35% vs 60%): a post-hoc lead only. H3 with the
measured 76 bps round trip closes 5m-1h on cost. H2/H4 not yet run. Details:
`docs/crypto-research-pass-2-results-h1-h3-2026-12-24.md`. Also: the equity paper session had ended
itself on 2026-12-23 16:27Z (host network outage to Alpaca, silence tolerance), holding its book.

## 2026-12-24 — Crypto pass 2: H2 killed, H5 pre-registered (ALG-98)

H2 (cross-sectional momentum, `crypto_wide`, monthly, top-3/5): mean OOS Sharpe -0.06, retention
-6%, deflated skill 0.47: killed. Addendum 1 pre-registers H5, a three-window trend vote on every
coin with one free parameter (a no-trade band), before anything is run. H4 dropped as redundant.

## 2026-12-25 — Crypto pass 2 ends: no edge found (ALG-98, ALG-116)

`trend_ensemble` (50/100/200-day vote on 17 coins) built test-first and run as pre-registered: mean
OOS Sharpe -0.04, deflated skill 0.05, pooled drawdown 58%. Killed. Pass 2 verdict: H1, H2, H5
killed, H3 closes intraday, H4 dropped; hold the benchmark. `docs/crypto-research-pass-2-results-h5-2026-12-25.md`.

## 2026-12-26 — Crypto pass 3 pre-registered (ALG-117)

Family of 9 mechanisms (25 trials on BTC+ETH, cap 60 for the pass), an "inconclusive" outcome with a
small forward paper run as its next step, costs at 40/76/120 bps, holdout looked at once.
`docs/crypto-research-pass-3-scope-2026-12-26.md`.

## 2026-12-26 — Indicator library for crypto pass 3 (ALG-118)

Added `ema`, `macd`, `atr` and `adx` (Wilder), `stochastic`, `donchian` (excludes the latest bar, so
a breakout is possible) and `regression_slope` to `strategies/indicators.py`, each with a
hand-computed test and a test that the value depends only on the bars passed. EMA and Wilder values
depend slightly on where the window starts (their seed), so strategies must request a fixed history
length every bar.

## 2026-12-27 — Pass 3 trend strategies (ALG-119)

`ema_cross`, `macd_cross`, `donchian_breakout` and `adx_trend` (F1-F4 of the pass-3 scope), long-or-cash,
emitting on state flips like `sma_crossover`. Test-writing note: MACD equals its own signal line on a
straight ramp and re-arms on a decelerating fall, so it needs curved test series; that is MACD's real
behaviour, not a bug. F0 (the fixed 50-day filter) needs no new code: `sma_crossover fast=1 slow=50`.

## 2026-12-27 — Weekly trend gate (ALG-121)

`weekly_closes` and `weekly_trend_up` in `strategies/indicators.py`: builds ISO-week closes from daily
bars, counting a week only once it is complete (a later week exists, or its last bar is a Sunday), so
a gate never reads the week in progress. Pass-3's reversion strategies use it as the optional gate.

## 2026-12-27 — Pass 3 reversion strategies (ALG-120)

`bollinger_reversion` (buy below the lower band, sell at the mid-line) and `stochastic_reversion`
(buy %K < 20, sell %K > 80), each with an optional `gate` that allows **entries** only while the
weekly trend is up (buy dips in rising markets, never in falling ones); exits ignore the gate.
`LongOrCash` in `trend_family.py` lost its leading underscore as it is now shared.

## 2026-12-27 — Exit overlay: ATR stop/target, trailing and time exits (ALG-122, ADR-0092)

Built as a wrapper strategy rather than an engine feature, so no engine, broker or sizer code
changed and existing equity output is untouched by construction. Exits become `TargetWeight(sym, 0)`
on a completed bar and fill next open. Re-entry on a stateless signal is blocked until the inner
strategy next says flat (mutation-checked: removing the block fails 2 tests). `filter_with_exits`
is pass-3's F8 (price above SMA50 plus any exit). Intrabar stop fills are not modelled.

## 2026-12-27 — Candlestick signals (ALG-123, exploratory)

`doji_reversal`, `engulfing_reversal`, `hammer_reversal`: exact bar-shape definitions in
`strategies/candles.py`, no free parameters (buy a pattern bar that follows a 3-bar decline, hold 5
bars). The decline is measured on the bar *before* the pattern: a big green engulfing bar closes above
the decline by construction, so testing the pattern bar itself could never fire.

## 2026-12-27 — Pass 3 run harness (ALG-124)

`scripts/pass3_run.py` runs the frozen family (16 sweeps, 25 trials, refuses any other count),
pooled OOS backtests for every grid member, and BTC+ETH buy-and-hold on the same basis, writing
`research/crypto-pass3/summary.md`. Scope clarification added (which grid member is judged).

## 2026-12-27 — Crypto pass 3 run: nothing survives, one lead stays inconclusive (ALG-125)

25 trials as frozen. Killed: EMA, MACD, Donchian, ADX gate, Bollinger, stochastic and the candlestick
strategies (under the frozen H0). Inconclusive: the fixed 50-day filter and its three exit variants
(one idea; exits add no return). Found along the way: the engine's `buy_and_hold` benchmark is
unstable across cost settings (+91% to +149%) because rejected entries are retried; a clean 50/50
hold is about +98%. Three rows would flip from killed to inconclusive against it, disclosed in
`docs/crypto-research-pass-3-results-2026-12-27.md`. Holdout not looked at.

## 2026-12-27 — Crypto buy-and-hold benchmark fixed (ALG-127)

`buy_and_hold` sized to 99.8% of cash, so on a 30-60 bps venue the first order was rejected and
retried until a gap-down left room, entering weeks late (+66% to +149% for the same BTC+ETH hold).
`buy_and_hold_for(costs)` now sets the headroom from the venue's per-side cost; the CLI backtest and
`--benchmark` use it. Equity costs keep `INVESTED_WEIGHT` exactly, so equity output is unchanged
(existing funding tests untouched). Corrected H0 is +90.4%; pass-3 addendum records three verdicts
that move from killed to inconclusive.

## 2026-12-28 — Wide-basket check of the 50-day filter pre-registered

`docs/crypto-research-wide-basket-check-2026-12-28.md`: 13 coins from `crypto_wide` chosen by a
mechanical history rule, 2 trials (all 13; the 11 non-BTC/ETH), pass-3 verdict rules, corrected H0,
200 bps stress added. Nothing run. Forward paper run on BTC+ETH (ALG-128) started the same day
and is unaffected.

## 2026-12-28 — Wide-basket check of the 50-day filter run (ALG-129)

Both pre-registered rows killed: W1 (13 coins) OOS Sharpe +0.04, beats H0 at shipped costs but flips
at 120 bps; W2 (11 non-BTC/ETH) OOS Sharpe -0.08. Drawdown cut vs buy-and-hold (60% vs 75%) is risk
reduction, not edge. Gain concentrated in BTC and ETH. Ledger at 221 trials. Results:
`docs/crypto-research-wide-basket-results-2026-12-28.md`.

## 2026-12-28 — Hourly trend check drafted (pre-registration, not frozen)

`docs/crypto-research-hourly-check-2026-12-28.md`: 3 trials (hourly SMA filter, 120/480/1200 bars,
BTC+ETH), 76 bps judged, 40 bps maker case illustrative only, data-density gate first. Awaiting
Jian's review before merge; nothing run.

## 2026-12-28 — Hourly trend check run (ALG-130)

Data gate passed (100% dense). All three pre-registered rows killed: SMA 120/480/1200 bars on BTC+ETH
1h, pooled OOS at 76 bps: -99%, -56%, -14% vs H0 +95%. Even the 40 bps maker case tops out at +57%,
below H0. Ledger at 233 trials. `docs/crypto-research-hourly-results-2026-12-28.md`.

## 2026-12-29 — Pre-trade caps count buys parked from earlier bars (ALG-114)

Finding: `Guardrails.check` ignored in-flight orders from earlier bars, so on a slow-fill venue each
bar saw the cap as empty and the book could exceed it (102% seen live on 12-21). Fix: the check now
takes the broker's `in_flight` and adds parked buys to the position, gross and sector caps (ADR-0089
amendment). Tests: unit cases plus an engine test with a late-settling broker (60% + 60% across two
bars used to end at 120%); both go red without the fix. Equity and crypto backtest output hashed
identical before and after. The running forward paper session was not restarted; it picks this up
on its next start.

## 2026-12-29 — Late-entering benchmarks are dropped (ALG-57)

Decision: yes, a threshold. A benchmark idle for more than `max(2, 2% of bars)` bars past the first
fillable one is reported unavailable (stderr warning, no benchmark-relative figures or paired
bootstrap) instead of printing a number to discount. 261 bars tolerates 5; the worst synthetic case
seen before (7) is now dropped. Healthy runs unchanged (hashed). After ALG-127 the crypto benchmark
enters on bar 1, so this is the guard against a repeat. ADR-0037 amended.

## 2026-12-30 — small-account rules (ALG-113, ALG-115)

- ALG-113: `make paper-preflight` fails a margin or shorting-enabled account; the divergence
  verdict opens with a `FAILURE` line when the venue fills an order the model rejected;
  `docs/pc-host.md` gains "Account setup". The 12-21 COST sell divergence was most likely a
  pre-market venue fill before the model's first priceable bar. The `crypto` account is
  multiplier 1, shorting off.
- ALG-115: `docs/small-account-rules-2026-12-30.md`. Cash-account and settlement rules for
  equities were not found in Alpaca's docs and are listed as open.

## 2026-12-30 — Dockerfile removed (ALG-99)

The Dockerfile and `.dockerignore` (KAN-683, #112) were built for the DigitalOcean plan,
which the always-on PC host replaced. Nothing ran from them or referenced them. Deleted by
Jian's decision; git history keeps them.
