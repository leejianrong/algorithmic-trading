# ruff: noqa: E501
"""scripts/pass3_run.py stays in step with the frozen pass-3 scope (ALG-124)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

from trading.strategies import STRATEGIES


def _load() -> ModuleType:
    path = Path(__file__).resolve().parents[2] / "scripts" / "pass3_run.py"
    spec = importlib.util.spec_from_file_location("pass3_run", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


pass3 = _load()

SWEEP_SAMPLE = """\
fold 0  IS 2021-01-01..2022-06-05 -> OOS 2022-06-06..2023-11-07  [band=0.1]  IS sharpe -0.16 -> OOS sharpe -0.00
fold 1  IS 2021-01-01..2023-11-07 -> OOS 2023-11-08..2025-04-10  [band=0.1]  IS sharpe -0.22 -> OOS sharpe +0.51
OUT-OF-SAMPLE mean sharpe -0.04 (in-sample -0.04; degradation -0.01, retained -32%)
1/3 fold(s) profitable out of sample
Deflated:      P(true Sharpe > that null best) = 0.05
"""


def test_the_family_is_the_scopes_25_trials_under_the_cap() -> None:
    assert pass3.planned_trials() == pass3.SCOPE_TRIALS == 25 <= pass3.TRIAL_CAP


def test_every_strategy_in_the_family_is_registered() -> None:
    for run in pass3.FAMILY:
        assert run.strategy in STRATEGIES


def test_parse_sweep_reads_the_headline_numbers() -> None:
    got = pass3.parse_sweep(SWEEP_SAMPLE)
    assert got["oos_sharpe"] == -0.04
    assert got["profitable"] == "1/3"
    assert got["deflated"] == 0.05
    assert got["retained_pct"] == -32.0
    assert got["fold_sharpes"] == "-0.00, +0.51"


def test_parse_backtest_reads_return_sharpe_and_drawdown() -> None:
    text = "Total return:  +19.67%\nSharpe:        0.30\nMax drawdown:  57.62%\n"
    assert pass3.parse_backtest(text) == {
        "return_pct": 19.67,
        "sharpe": 0.30,
        "max_dd_pct": 57.62,
    }


def test_commands_are_guardrails_off_and_log_to_the_shared_ledger() -> None:
    cmd = pass3.sweep_cmd(pass3.FAMILY[0])
    assert "--no-guardrails" in cmd and "--ledger" in cmd
    assert cmd[cmd.index("--ledger") + 1] == "research/crypto_research_ledger.jsonl"
    assert "--no-guardrails" in pass3.backtest_cmd("buy_and_hold", {})
