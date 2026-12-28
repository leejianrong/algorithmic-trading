#!/usr/bin/env python3
"""Run the hourly trend check exactly as frozen (ALG-130).

Terms: ``docs/crypto-research-hourly-check-2026-12-28.md``. Three trials (X1-X3: price above its
120/480/1200-bar SMA on BTC+ETH hourly bars), each a one-member walk-forward sweep recorded in the
shared ledger, then pooled out-of-sample backtests of the filter and of buy-and-hold (H0) at 40, 60
(shipped), 76 and 120 bps round trip. Run under the keys:

    dopbase run algorithmic-trading/crypto -- uv run --no-sync python scripts/hourly_run.py
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from pass3_run import FROM, LEDGER, POOLED_FROM, ROOT, TO, parse_backtest, parse_sweep

OUT = ROOT / "research" / "crypto-hourly"
SYMBOLS = "BTC/USD,ETH/USD"
WINDOWS = {"X1": 120, "X2": 480, "X3": 1200}
SCOPE_TRIALS = 3
# fee per side (the cost model adds 5 bps slippage): round trip = 2 * (fee + 5)
COSTS = {"40": 15.0, "60 shipped": None, "76": 33.0, "120": 55.0}
COMMON = [
    "--symbols", SYMBOLS, "--source", "alpaca", "--market", "crypto", "--interval", "1h",
    "--no-guardrails", "--max-position", "0.5",
]  # fmt: skip


def sweep_cmd(key: str, n: int) -> list[str]:
    return [
        "trading", "sweep", "--strategy", "sma_crossover", *COMMON, "--from", FROM, "--to", TO,
        "--param", "fast=1", "--param", f"slow={n}", "--rank-by", "sharpe", "--folds", "3",
        "--wf-mode", "anchored", "--bootstrap", "--ledger", LEDGER,
        "--hypothesis", f"ALG-130 hourly {key}: sma_crossover 1/{n}",
        "--out", f"research/crypto-hourly/{key}_walkforward.csv",
    ]  # fmt: skip


def backtest_cmd(strategy: str, n: int, fee: float | None) -> list[str]:
    params = ["--param", "fast=1", "--param", f"slow={n}"] if strategy == "sma_crossover" else []
    cost = [] if fee is None else ["--taker-fee-bps", f"{fee:g}"]
    return [
        "trading", "backtest", "--strategy", strategy, *params, *COMMON, *cost,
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
    if len(WINDOWS) != SCOPE_TRIALS:
        sys.exit("trial count differs from the pre-registration")
    OUT.mkdir(parents=True, exist_ok=True)
    lines = ["# Hourly trend check summary (BTC+ETH, 1h, guardrails off)", ""]
    for key, n in WINDOWS.items():
        text = run(sweep_cmd(key, n), args.dry_run)
        (OUT / f"{key}_walkforward.txt").write_text(text)
        lines += [f"## {key} (SMA {n} bars)", "", f"walk-forward: {parse_sweep(text)}", "",
                  "| cost (round trip bps) | filter return % | Sharpe | max DD % "
                  "| H0 return % | H0 Sharpe | H0 max DD % |",
                  "|---|---|---|---|---|---|---|"]  # fmt: skip
        for label, fee in COSTS.items():
            f = parse_backtest(run(backtest_cmd("sma_crossover", n, fee), args.dry_run))
            h = parse_backtest(run(backtest_cmd("buy_and_hold", n, fee), args.dry_run))
            lines.append(
                f"| {label} | {f['return_pct']} | {f['sharpe']} | {f['max_dd_pct']} | "
                f"{h['return_pct']} | {h['sharpe']} | {h['max_dd_pct']} |"
            )
        lines.append("")
    if not args.dry_run:
        (OUT / "summary.md").write_text("\n".join(lines) + "\n")
        print("wrote", OUT / "summary.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
