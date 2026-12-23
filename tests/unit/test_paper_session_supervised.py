"""``paper_session.sh run`` and the systemd unit that supervises it (ALG-51)."""

from __future__ import annotations

import configparser
import os
import stat
import subprocess
import time
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parents[2]
_SCRIPT = _REPO_ROOT / "scripts" / "paper_session.sh"
_UNIT = _REPO_ROOT / "deploy" / "systemd" / "trading-paper.service"
# A market no real session uses, so the already-running check cannot see a live one.
_MARKET = "stubmarket"


def _run(tmp_path: Path, exit_code: int) -> subprocess.CompletedProcess[str]:
    """Run the supervisor entry point with a stub ``uv`` that exits ``exit_code``."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    uv = bin_dir / "uv"
    uv.write_text(f'#!/bin/bash\necho "stub uv: $*"\nexit {exit_code}\n')
    uv.chmod(uv.stat().st_mode | stat.S_IEXEC)
    env = {
        **os.environ,
        "PATH": f"{bin_dir}:{os.environ['PATH']}",
        "PAPER_OUT_ROOT": str(tmp_path / "out"),
        "PAPER_MARKET": _MARKET,
        "PAPER_ENV_FILE": "/nonexistent",
        "PAPER_DOPBASE_ENV": "",
    }
    return subprocess.run(
        [str(_SCRIPT), "run"], cwd=_REPO_ROOT, env=env, capture_output=True, text=True, timeout=30
    )


@pytest.mark.parametrize("code", [0, 1, 2])
def test_the_session_exit_code_is_the_units_exit_code(tmp_path: Path, code: int) -> None:
    assert _run(tmp_path, code).returncode == code


def test_each_start_gets_a_fresh_out_dir_and_records_itself(tmp_path: Path) -> None:
    first = _run(tmp_path, 1)
    out = Path((tmp_path / "out" / ".last-launch").read_text().strip())
    env = (_REPO_ROOT / out / "launch.env").read_text()

    assert "MODE=systemd" in env and "stub uv: run trading paper" in first.stdout
    assert (_REPO_ROOT / out / "launch.cmd").exists()
    # The out dir is relative to PAPER_OUT_ROOT, which is absolute here.
    assert out.is_absolute() and out.parent == tmp_path / "out"

    time.sleep(1.1)  # the out dir is named by the second
    _run(tmp_path, 1)
    assert len(list((tmp_path / "out").glob("*-supervised"))) == 2


def test_the_unit_restarts_a_crash_but_not_a_clean_exit_or_bad_flags() -> None:
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    parser.optionxform = str  # type: ignore[assignment, method-assign]
    parser.read(_UNIT)
    service = parser["Service"]
    assert service["Restart"] == "on-failure"
    assert service["RestartPreventExitStatus"] == "2"
    assert service["ExecStart"].endswith("paper_session.sh run")
    assert service["KillSignal"] == "SIGTERM"
    # A crash loop must give up: a finite burst inside a window.
    unit = parser["Unit"]
    assert int(unit["StartLimitBurst"]) <= 5
    assert int(unit["StartLimitIntervalSec"]) >= 600
    # No secret may live in the unit.
    assert "ALPACA" not in _UNIT.read_text()


def test_the_dashboard_unit_is_loopback_only_and_never_syncs_the_venv() -> None:
    unit_path = _UNIT.with_name("trading-dashboard.service")
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    parser.optionxform = str  # type: ignore[assignment, method-assign]
    parser.read(unit_path)
    start = parser["Service"]["ExecStart"]
    assert "--host 127.0.0.1" in start
    assert ".venv/bin/trading" in start  # not `uv run`, which may sync (ALG-110)
    assert "--no-sync" in start or "uv run" not in start
    assert parser["Service"]["Restart"] == "on-failure"
    assert "ALPACA" not in unit_path.read_text()
