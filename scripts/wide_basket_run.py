#!/usr/bin/env python3
"""Run the wide-basket check of the 50-day filter exactly as frozen (ALG-129).

Terms: ``docs/crypto-research-wide-basket-check-2026-12-28.md``. Two trials (W1: 13 coins,
W2: the 11 non-BTC/ETH coins), each a one-member walk-forward sweep recorded in the shared
ledger, then pooled out-of-sample backtests of the filter and of equal-weight buy-and-hold (H0)
at the shipped costs and at 40/76/120/200 bps round trip, and a descriptive per-coin table.
Run under the keys:

    dopbase run algorithmic-trading/crypto -- uv run --no-sync python scripts/wide_basket_run.py
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from pass3_run import FROM, LEDGER, POOLED_FROM, ROOT, TO, parse_backtest, parse_sweep

OUT = ROOT / "research" / "crypto-wide-basket"
W1 = (
    "BTC",
    "ETH",
    "LINK",
    "LTC",
    "BCH",
    "DOGE",
    "UNI",
    "BAT",
    "AAVE",
    "GRT",
    "SUSHI",
    "AVAX",
    "YFI",
)
W2 = tuple(c for c in W1 if c not in ("BTC", "ETH"))
SCOPE_TRIALS = 2
FILTER = ["--param", "fast=1", "--param", "slow=50"]
# fee per side (slippage 5 bps is added by the cost model): round trip = 2 * (fee + 5)
COSTS = {"shipped": None, "40": 15.0, "76": 33.0, "120": 55.0, "200": 95.0}


def sym(coins: tuple[str, ...]) -> str:
    return ",".join(f"{c}/USD" for c in coins)


def common(coins: tuple[str, ...]) -> list[str]:
    return [
        "--symbols", sym(coins), "--source", "alpaca", "--market", "crypto", "--interval", "1d",
        "--no-guardrails", "--max-position", "0.5",
    ]  # fmt: skip


def sweep_cmd(key: str, coins: tuple[str, ...]) -> list[str]:
    return [
        "trading", "sweep", "--strategy", "sma_crossover", *common(coins), "--from", FROM,
        "--to", TO, "--param", "fast=1", "--param", "slow=50", "--rank-by", "sharpe",
        "--folds", "3", "--wf-mode", "anchored", "--bootstrap", "--ledger", LEDGER,
        "--hypothesis", f"ALG-129 wide basket {key}: sma_crossover 1/50",
        "--out", f"research/crypto-wide-basket/{key}_walkforward.csv",
    ]  # fmt: skip


def backtest_cmd(strategy: str, coins: tuple[str, ...], fee: float | None) -> list[str]:
    params = FILTER if strategy == "sma_crossover" else []
    cost = [] if fee is None else ["--taker-fee-bps", f"{fee:g}"]
    return [
        "trading", "backtest", "--strategy", strategy, *params, *common(coins), *cost,
        "--from", POOLED_FROM, "--to", TO,
    ]  # fmt: skip


def run(cmd: list[str], dry: bool) -> str:
    print("$", " ".join(cmd), flush=True)
    if dry:
        return ""
    proc = subprocess.run(
        [str(Path(sys.executable).with_name(cmd[0])), *cmd[1:]],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )  # fmt: skip
    if proc.returncode != 0:
        sys.exit(f"command failed ({proc.returncode}): {' '.join(cmd)}\n{proc.stderr[-800:]}")
    return proc.stdout


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    baskets = {"W1": W1, "W2": W2}
    if len(baskets) != SCOPE_TRIALS:
        sys.exit("trial count differs from the pre-registration")

    lines = ["# Wide-basket check summary (1d, guardrails off)", ""]
    for key, coins in baskets.items():
        text = run(sweep_cmd(key, coins), args.dry_run)
        (OUT / f"{key}_walkforward.txt").write_text(text)
        lines += [f"## {key} ({len(coins)} coins)", "", f"walk-forward: {parse_sweep(text)}", "",
                  "| cost (round trip bps) | filter return % | Sharpe | max DD % "
                  "| H0 return % | H0 Sharpe | H0 max DD % |",
                  "|---|---|---|---|---|---|---|"]  # fmt: skip
        for label, fee in COSTS.items():
            f = parse_backtest(run(backtest_cmd("sma_crossover", coins, fee), args.dry_run))
            h = parse_backtest(run(backtest_cmd("buy_and_hold", coins, fee), args.dry_run))
            lines.append(
                f"| {label} | {f['return_pct']} | {f['sharpe']} | {f['max_dd_pct']} | "
                f"{h['return_pct']} | {h['sharpe']} | {h['max_dd_pct']} |"
            )
        lines.append("")
    lines += ["## Per coin (descriptive only, shipped costs, pooled OOS)", "",
              "| coin | filter return % | Sharpe | max DD % | hold return % | hold max DD % |",
              "|---|---|---|---|---|---|"]  # fmt: skip
    for coin in W1:
        f = parse_backtest(run(backtest_cmd("sma_crossover", (coin,), None), args.dry_run))
        h = parse_backtest(run(backtest_cmd("buy_and_hold", (coin,), None), args.dry_run))
        lines.append(f"| {coin} | {f['return_pct']} | {f['sharpe']} | {f['max_dd_pct']} | "
                     f"{h['return_pct']} | {h['max_dd_pct']} |")  # fmt: skip
    if not args.dry_run:
        (OUT / "summary.md").write_text("\n".join(lines) + "\n")
        print("wrote", OUT / "summary.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
