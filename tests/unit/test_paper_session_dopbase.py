"""``PAPER_DOPBASE_ENV`` wraps the session command inside the launcher.

tmux does not inherit the caller's environment, so Dopbase must wrap the command
that tmux/setsid runs, not the launcher itself.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
_SCRIPT = _REPO_ROOT / "scripts" / "paper_session.sh"


def _cmd(env_assign: str) -> list[str]:
    probe = f"""
set -euo pipefail
source {_SCRIPT!s}
{env_assign}
PAPER_ENV_FILE=/nonexistent
build_cmd /tmp/paper_session_dopbase_test_out
printf '%s\\0' "${{CMD[@]}}"
"""
    result = subprocess.run(
        ["bash", "-c", probe], cwd=_REPO_ROOT, capture_output=True, text=True, timeout=10
    )
    assert result.returncode == 0, result.stderr
    return result.stdout.split("\0")[:-1]


def test_dopbase_env_prefixes_the_command() -> None:
    cmd = _cmd("PAPER_DOPBASE_ENV=algorithmic-trading/paper")
    assert cmd[:6] == ["dopbase", "run", "algorithmic-trading/paper", "--", "uv", "run"]
    assert "paper" in cmd and "--live" in cmd


def test_unset_leaves_the_command_unchanged() -> None:
    cmd = _cmd("PAPER_DOPBASE_ENV=''")
    assert cmd[:2] == ["uv", "run"]
    assert "dopbase" not in cmd
