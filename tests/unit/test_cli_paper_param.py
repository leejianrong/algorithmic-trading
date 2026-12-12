"""`trading paper --param name=value` (ALG-62).

`paper` built its strategy with constructor defaults, so a parameter that a sweep or
a backtest could set (e.g. cross_sectional's rebalance_days) was unreachable live.
It now takes the same repeatable, single-valued `--param` as `backtest`, parsed and
validated by the same code before any data is fetched. Offline (`--source synthetic`).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from typer.testing import CliRunner, Result

from trading.cli import app

runner = CliRunner()

_RANGE = ["--from", "2021-01-01", "--to", "2021-12-31"]


def _paper(out_dir: Path, *extra: str) -> Result:
    return runner.invoke(
        app,
        [
            "paper",
            "--strategy",
            "sma_crossover",
            "--symbols",
            "AAA,BBB",
            "--source",
            "synthetic",
            "--seed",
            "5",
            "--out",
            str(out_dir),
            *_RANGE,
            *extra,
        ],
    )


def _payload(out_dir: Path) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((out_dir / "result.json").read_text())
    return data


def test_no_flag_leaves_result_json_without_params(tmp_path: Path) -> None:
    assert _paper(tmp_path).exit_code == 0
    assert "strategy_params" not in _payload(tmp_path)


def test_param_changes_the_run_and_is_recorded(tmp_path: Path) -> None:
    default_dir, tuned_dir = tmp_path / "default", tmp_path / "tuned"
    assert _paper(default_dir).exit_code == 0
    tuned = _paper(tuned_dir, "--param", "fast=3", "--param", "slow=8")
    assert tuned.exit_code == 0, tuned.output
    assert _payload(tuned_dir)["strategy_params"] == {"fast": 3, "slow": 8}
    assert _payload(tuned_dir)["metrics"] != _payload(default_dir)["metrics"]


def test_unknown_param_exits_2_and_lists_valid_names(tmp_path: Path) -> None:
    result = _paper(tmp_path, "--param", "nope=1")
    assert result.exit_code == 2
    assert "valid names" in result.output
    assert not (tmp_path / "result.json").exists()


def test_a_grid_is_refused_because_that_is_a_sweep(tmp_path: Path) -> None:
    result = _paper(tmp_path, "--param", "fast=3,5")
    assert result.exit_code == 2
    assert "sweep" in result.output
