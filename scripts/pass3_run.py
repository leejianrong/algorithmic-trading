#!/usr/bin/env python3
"""Run crypto research pass 3 exactly as frozen (ALG-124).

The family, grids and trial counts below are copied from
``docs/crypto-research-pass-3-scope-2026-12-26.md`` and must match it: the script refuses to run if
the planned trial count differs from the scope's 25 (BTC+ETH) or exceeds the cap of 60.

Per mechanism it runs ``trading sweep`` (anchored 3-fold walk-forward, bootstrap, shared ledger,
guardrails off) and, for every grid member, one pooled ``trading backtest`` over the combined
out-of-sample span, then writes ``research/crypto-pass3/summary.md`` plus the raw outputs.
Benchmarks (BTC+ETH buy-and-hold on the same basis) are run first. Run under the keys:

    dopbase run algorithmic-trading/paper -- uv run --no-sync python scripts/pass3_run.py
"""

from __future__ import annotations

import argparse
import itertools
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "research" / "crypto-pass3"
LEDGER = "research/crypto_research_ledger.jsonl"
SYMBOLS = "BTC/USD,ETH/USD"
FROM, TO = "2021-01-01", "2026-09-12"
POOLED_FROM = "2022-06-06"  # start of the first out-of-sample fold
SCOPE_TRIALS, TRIAL_CAP = 25, 60


@dataclass(frozen=True)
class Run:
    """One ``trading sweep`` invocation: a strategy and its parameter grid."""

    key: str
    strategy: str
    grid: dict[str, tuple[float, ...]] = field(default_factory=dict)

    @property
    def trials(self) -> int:
        n = 1
        for values in self.grid.values():
            n *= len(values)
        return n

    def members(self) -> list[dict[str, float]]:
        names = list(self.grid)
        return [
            dict(zip(names, combo, strict=True)) for combo in itertools.product(*self.grid.values())
        ]


# Mirrors the scope's table. Grids whose members are not a cross product run one member per Run.
FAMILY: tuple[Run, ...] = (
    Run("F0", "sma_crossover", {"fast": (1,), "slow": (50,)}),
    Run("F1a", "ema_cross", {"fast": (10,), "slow": (50,)}),
    Run("F1b", "ema_cross", {"fast": (20,), "slow": (100,)}),
    Run("F1c", "ema_cross", {"fast": (50,), "slow": (200,)}),
    Run("F2a", "macd_cross", {"fast": (12,), "slow": (26,), "signal": (9,)}),
    Run("F2b", "macd_cross", {"fast": (24,), "slow": (52,), "signal": (18,)}),
    Run("F3", "donchian_breakout", {"n": (20, 50, 100)}),
    Run("F4", "adx_trend", {"window": (50,), "adx_period": (14,), "threshold": (20, 25)}),
    Run("F5", "bollinger_reversion", {"n": (20,), "k": (2.0, 2.5), "gate": (0, 1)}),
    Run("F6", "stochastic_reversion", {"gate": (0, 1)}),
    Run("F7a", "doji_reversal"),
    Run("F7b", "engulfing_reversal"),
    Run("F7c", "hammer_reversal"),
    Run("F8a", "filter_with_exits", {"window": (50,), "stop_atr": (2.0, 3.0)}),
    Run("F8b", "filter_with_exits", {"window": (50,), "trail_atr": (3.0,)}),
    Run("F8c", "filter_with_exits", {"window": (50,), "max_bars": (20, 40)}),
)

COMMON = [
    "--symbols", SYMBOLS, "--source", "alpaca", "--market", "crypto", "--interval", "1d",
    "--no-guardrails", "--max-position", "0.5",
]  # fmt: skip


def planned_trials() -> int:
    return sum(run.trials for run in FAMILY)


def _param_args(params: dict[str, float]) -> list[str]:
    return [a for k, v in params.items() for a in ("--param", f"{k}={v:g}")]


def sweep_cmd(run: Run) -> list[str]:
    params = {k: ",".join(f"{v:g}" for v in vs) for k, vs in run.grid.items()}
    args = [a for k, v in params.items() for a in ("--param", f"{k}={v}")]
    return [
        "trading", "sweep", "--strategy", run.strategy, *COMMON, "--from", FROM, "--to", TO,
        *args, "--rank-by", "sharpe", "--folds", "3", "--wf-mode", "anchored", "--bootstrap",
        "--ledger", LEDGER, "--hypothesis", f"ALG-125 pass 3 {run.key}: {run.strategy}",
        "--out", f"research/crypto-pass3/{run.key}_walkforward.csv",
    ]  # fmt: skip


def backtest_cmd(strategy: str, params: dict[str, float]) -> list[str]:
    return [
        "trading", "backtest", "--strategy", strategy, *_param_args(params), *COMMON,
        "--from", POOLED_FROM, "--to", TO,
    ]  # fmt: skip


_NUM = r"([+-]?\d+(?:\.\d+)?)"


def parse_sweep(text: str) -> dict[str, float | str | None]:
    """Pull the headline numbers out of a ``trading sweep`` report."""

    def grab(pattern: str) -> float | None:
        m = re.search(pattern, text)
        return float(m.group(1)) if m else None

    folds = re.findall(r"OOS sharpe " + _NUM, text)
    profitable = re.search(r"(\d)/(\d) fold\(s\) profitable", text)
    chosen = re.findall(r"\[([^\]]+)\]\s+IS sharpe", text)
    return {
        "oos_sharpe": grab(r"OUT-OF-SAMPLE mean sharpe " + _NUM),
        "retained_pct": grab(r"retained " + _NUM + "%"),
        "profitable": f"{profitable.group(1)}/{profitable.group(2)}" if profitable else None,
        "deflated": grab(r"P\(true Sharpe > that null best\) = " + _NUM),
        "fold_sharpes": ", ".join(folds),
        "chosen": " | ".join(chosen),
    }


def parse_backtest(text: str) -> dict[str, float | None]:
    def grab(label: str) -> float | None:
        m = re.search(label + r":\s+" + _NUM, text)
        return float(m.group(1)) if m else None

    return {
        "return_pct": grab("Total return"),
        "sharpe": grab("Sharpe"),
        "max_dd_pct": grab("Max drawdown"),
    }


def _run(cmd: list[str], dry: bool) -> str:
    print("$", " ".join(cmd))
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
    ap.add_argument("--dry-run", action="store_true", help="print the commands only")
    ap.add_argument("--only", help="run one Run key, e.g. F3")
    args = ap.parse_args()

    if planned_trials() != SCOPE_TRIALS or planned_trials() > TRIAL_CAP:
        sys.exit(f"planned trials {planned_trials()} != scope's {SCOPE_TRIALS} (cap {TRIAL_CAP})")
    OUT.mkdir(parents=True, exist_ok=True)

    lines = ["# Pass 3 summary (BTC+ETH, 1d, guardrails off)", ""]
    bh = parse_backtest(_run(backtest_cmd("buy_and_hold", {}), args.dry_run))
    lines += [f"Buy-and-hold BTC+ETH, pooled {POOLED_FROM}..{TO}: {bh}", ""]
    lines += ["| run | strategy | OOS Sharpe | folds+ | retained % | deflated | chosen per fold |",
              "|---|---|---|---|---|---|---|"]  # fmt: skip
    pooled: list[str] = []
    for run in FAMILY:
        if args.only and run.key != args.only:
            continue
        text = _run(sweep_cmd(run), args.dry_run)
        (OUT / f"{run.key}_walkforward.txt").write_text(text)
        s = parse_sweep(text)
        lines.append(
            f"| {run.key} | {run.strategy} | {s['oos_sharpe']} | {s['profitable']} | "
            f"{s['retained_pct']} | {s['deflated']} | {s['chosen']} |"
        )
        for member in run.members():
            b = parse_backtest(_run(backtest_cmd(run.strategy, member), args.dry_run))
            pooled.append(f"| {run.key} | {run.strategy} {member} | {b['return_pct']} | "
                          f"{b['sharpe']} | {b['max_dd_pct']} |")  # fmt: skip
    lines += ["", "## Pooled out-of-sample backtests (every grid member)", "",
              "| run | member | return % | Sharpe | max drawdown % |", "|---|---|---|---|---|",
              *pooled]  # fmt: skip
    if not args.dry_run:
        (OUT / "summary.md").write_text("\n".join(lines) + "\n")
        print("wrote", OUT / "summary.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
