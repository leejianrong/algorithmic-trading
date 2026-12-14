# One-command dev loop (dev-playbook principle 17). Every target is stack-aware
# via `uv run`, so a newcomer needs only `make setup` then `make check`.

.PHONY: coverage help setup install-hooks check lint format typecheck test test-integration test-network test-all audit ci-local paper-preflight paper-dryrun paper-live paper-stop paper-status paper-flatten

# Bare `make` prints this list; it never *does* anything. Before this, the default
# goal was whatever came first in the file -- `setup` -- so a reflexive `make` ran
# `uv sync --frozen`, which syncs the environment to the base lockfile and therefore
# **uninstalls the `alpaca` extra**. Observed, not theorised: it silently removed
# alpaca-py the day before a live paper run. `make paper-preflight` catches it
# ([FAIL] alpaca extra), but a default goal with side effects is the wrong default.
.DEFAULT_GOAL := help

help:  ## Show this list of targets.
	@echo "Targets (make <target>):"
	@echo
	@grep -hE '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
	  | sort \
	  | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}'
	@echo
	@echo "Dry-run any target without executing it:  make -n <target>"

setup:  ## Install locked deps and the pre-push hook. NOTE: drops optional extras.
	uv sync --frozen
	$(MAKE) install-hooks
	@echo
	@echo "NOTE: 'uv sync --frozen' installs the LOCKED BASE deps only, so any"
	@echo "      optional extra you had is now gone. Re-add what you need, e.g."
	@echo "      uv sync --extra alpaca      (live paper trading)"
	@echo "      uv sync --extra dashboard   (the web dashboard server)"

install-hooks:  ## Point git at the versioned hooks in .githooks/.
	git config core.hooksPath .githooks
	chmod +x .githooks/*
	@echo "pre-push hook installed (bypass a single push with: git push --no-verify)"

# --- The fast gate: what pre-push runs and what cheap CI mirrors -------------
check: lint typecheck test  ## Fast gate: lint + type-check + no-infra tests.

lint:  ## Static lint + format check (mirrors CI's lint job).
	uv run ruff check .
	uv run ruff format --check .

format:  ## Auto-format.
	uv run ruff format .

typecheck:  ## Strict type-check.
	uv run mypy

test:  ## Fast test layer only (no network, no infra).
	uv run pytest

coverage:  ## Fast layer with line coverage; fails under the floor (measured 95% on 2026-12-14). Not a merge gate.
	uv run pytest --cov=trading --cov-report=term-missing:skip-covered --cov-fail-under=90

# --- Heavier layers: CI-only, opt-in ----------------------------------------
# Split by what can block a merge (ADR-0040): `test-integration` is the REQUIRED
# CI job and must stay offline; `test-network` is the nightly, non-required one.
test-integration:  ## Integration layer, offline (needs optional extras / broker creds; no internet).
	uv run pytest -m "integration and not network"

test-network:  ## Live provider-contract layer (yfinance + Alpaca). Nightly in CI; never gates a merge.
	uv run pytest -m network

test-all:  ## Every layer, including integration, network and e2e.
	uv run pytest -o addopts="-ra --strict-markers"

audit:  ## Vulnerability scan of locked dependencies.
	uv run pip-audit

ci-local:  ## Everything on CI's merge path, locally (the six required checks).
	$(MAKE) check
	$(MAKE) test-integration
	$(MAKE) audit
	@echo "Merge-path checks done. The nightly live-provider job is: make test-network"

# --- The unattended live paper run (docs/monday-divergence-run.md) -----------
# Wrappers over one already-tested command, not new logic. They add the three
# things an overnight run needs and the CLI does not provide: a preflight, a
# --out that is unique per launch (ADR-0048 truncates fill_divergence.csv at
# session start, so a retry into an occupied directory destroys the previous
# attempt's rows), and a detached launch (SIGHUP finalizes and stops a foreground run; detaching keeps it trading). The raw
# command stays visible: it is echoed at every launch and written to
# <out>/launch.cmd. Nothing here runs in CI or touches `check`.
PAPER_STRATEGY ?= sma_crossover
PAPER_SYMBOLS ?= @blue20
PAPER_INTERVAL ?= 5m
# us_equity | crypto. Picks calendar, completeness, risk posture and costs at once
# (ADR-0057/0060) -- and on crypto it also drops --data-feed, which the crypto
# client refuses at construction (ADR-0058 §9). The crypto divergence run is
#   make paper-live PAPER_MARKET=crypto PAPER_SYMBOLS=@crypto10 \
#       PAPER_EXTRA_ARGS="--max-position 0.01"
# -- see docs/crypto-divergence-run.md.
PAPER_MARKET ?= us_equity
PAPER_DATA_FEED ?=
PAPER_DATE ?= 2026-08-10
PAPER_OUT_ROOT ?= results/paper
PAPER_ENV_FILE ?= .env
# Inject the keys from Dopbase instead of a file, e.g. PAPER_DOPBASE_ENV=algorithmic-trading/paper
PAPER_DOPBASE_ENV ?=
# Anything else the session should carry, e.g. PAPER_EXTRA_ARGS="--max-empty-polls 24".
PAPER_EXTRA_ARGS ?=
# stop/status act on the last launch unless told otherwise:
#   make paper-stop PAPER_OUT=results/paper/2026-08-10T133000Z-divergence
PAPER_OUT ?=
# auto (tmux if installed, else setsid) | tmux | setsid.
PAPER_LAUNCHER ?= auto
export PAPER_STRATEGY PAPER_SYMBOLS PAPER_INTERVAL PAPER_MARKET PAPER_DATA_FEED
export PAPER_DATE PAPER_OUT_ROOT PAPER_ENV_FILE PAPER_DOPBASE_ENV
export PAPER_EXTRA_ARGS PAPER_OUT PAPER_LAUNCHER
# `uv run --env-file` errors on a missing file, and the keys may already be
# exported, so the flag is conditional on the file being there.
PAPER_ENV_ARG := $(if $(wildcard $(PAPER_ENV_FILE)),--env-file $(PAPER_ENV_FILE),)
PAPER_DOPBASE_RUN := $(if $(PAPER_DOPBASE_ENV),dopbase run $(PAPER_DOPBASE_ENV) --,)

paper-preflight:  ## Read-only pre-run checks (SDK, creds, flat account, venue clock). Non-zero if not clean.
	$(PAPER_DOPBASE_RUN) uv run $(PAPER_ENV_ARG) python scripts/paper_preflight.py

paper-dryrun:  ## Acceptance test: the real command into a scratch --out, stopping at the first quiet poll.
	PAPER_EXTRA_ARGS="--max-empty-polls 1" ./scripts/paper_session.sh dryrun

paper-live:  ## Launch the real run detached (tmux, else setsid) into a fresh timestamped --out.
	./scripts/paper_session.sh launch

paper-stop:  ## Stop the launched session with SIGTERM so it finalizes (ADR-0043). Never SIGKILL.
	./scripts/paper_session.sh stop

paper-status:  ## Where the launched run's artifacts are, its state file, and the tail of its console.
	./scripts/paper_session.sh status

paper-flatten:  ## Liquidate the account after a session (KAN-829): cancel working BUYs, sell every position.
	$(PAPER_DOPBASE_RUN) uv run $(PAPER_ENV_ARG) python scripts/paper_flatten.py
