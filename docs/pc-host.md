# Running the paper trader on the always-on PC

Replaces the DigitalOcean VPS plan (ALG-53, 2026-12-09): the owner's desktop runs 24/7 and
is the host. This page is what is true of *this machine* and what is still open. Nothing
here is applied automatically.

## State of the machine (read 2026-12-12, re-check before relying on it)

| Concern | Now | Verdict |
|---|---|---|
| Suspend on idle | GNOME `sleep-inactive-ac-type` = `nothing` | OK |
| Suspend targets | `sleep/suspend/hibernate.target` are `static` (not masked) | A lid, button or another tool can still suspend it; see below |
| Survives logout | `loginctl` Linger = yes | OK: user services and tmux outlive the login |
| Clock | NTP synced, zone `Asia/Singapore` | Fine: the bench stamps bars in UTC and Alpaca's clock is New York; only *display* is SGT |
| Launcher | `tmux` and `setsid` present | `make paper-live` works as-is |

## Why suspend matters most

The only crash on record (2026-09-10, see
`paper-incubation-sma-crossover-results-2026-09-13.md`) was the host suspending or
rebooting overnight: `finalize()` never ran, so `result.json` was never written. A
session that is SIGKILLed or suspended loses its summary by design (ADR-0048, ADR-0043).
Make the OS unable to suspend, not merely unlikely to:

```bash
# needs sudo: run by hand, this repo does not do it for you
sudo systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target
```

Undo with `sudo systemctl unmask ...`. Also keep the machine on a UPS if power cuts are
common; a power loss is the same as a SIGKILL.

## Credentials

Paper keys only (ADR-0018). They live in Dopbase (project `algorithmic-trading`,
environment `paper`), never in a file or shell history. Store them once, in your own
terminal (masked prompts):

```bash
dopbase secret set algorithmic-trading/paper ALPACA_API_KEY
dopbase secret set algorithmic-trading/paper ALPACA_SECRET_KEY
dopbase secret list algorithmic-trading/paper   # key names only
make paper-preflight PAPER_DOPBASE_ENV=algorithmic-trading/paper
make paper-live PAPER_DOPBASE_ENV=algorithmic-trading/paper
```

`PAPER_DOPBASE_ENV` wraps the command as `dopbase run <ref> -- uv run ...` *inside* the
tmux/setsid launch, because tmux does not inherit the caller's environment.
File-based keys still work: `PAPER_ENV_FILE=<path>`.

Rotating a key means re-running `dopbase secret set` and restarting the session. The bench defaults to the paper endpoint and a
test pins it (`test_alpaca_real_client_guards.py`); do not point it at a live account
without a new decision.

## Running a session

Use the existing, tested path: `make paper-preflight`, then `make paper-live`
(tmux, else setsid), and `make paper-stop` (SIGTERM). Crypto:
`make paper-live PAPER_MARKET=crypto PAPER_SYMBOLS=@crypto10` (see
`crypto-divergence-run.md`). Never overlap two live sessions on the one paper account.

## What is NOT solved: automatic restart (ALG-51)

A systemd unit with `Restart=on-failure` is the natural supervisor, and a draft is below,
but **do not enable it yet**. Two things make an automatic restart unsafe today:

1. The duplicate-order guard is process-local, so a restarted session forgets which
   orders were working at the venue and can stack a second one. Crypto orders are GTC and
   never expire (ADR-0058).
2. Whether `paper_state.json` resume works across a restart has never been executed.

Also still open: a transient network error on `submit_order` ends the session (ADR-0088
only retries reads), and the divergence report cannot see the crypto fee.

```ini
# ~/.config/systemd/user/trading-paper.service   (DRAFT, untested, do not enable)
[Service]
WorkingDirectory=%h/projects/algorithmic-trading
EnvironmentFile=%h/.config/trading/alpaca.env
ExecStart=/usr/bin/env uv run trading paper --live --divergence \
  --strategy sma_crossover --symbols @crypto10 --market crypto --broker alpaca \
  --source alpaca --interval 1h --out results/paper/systemd
Restart=on-failure
RestartSec=60
StartLimitIntervalSec=3600
StartLimitBurst=3
KillSignal=SIGTERM
TimeoutStopSec=120
```

`Restart=on-failure` leaves a clean exit (exit 0, e.g. a stop policy firing) alone, which
is the distinction ALG-51 asks for. A fixed `--out` is also wrong for restarts, because
ADR-0048 truncates `fill_divergence.csv` at session start: ALG-50 must give each start its
own directory first.

## Done when (ALG-53)

- [ ] Sleep targets masked (command above, run by the owner).
- [ ] Alpaca paper keys stored in Dopbase (`dopbase secret list` shows both names).
- [ ] One full supervised session survives an overnight run (try `PAPER_EXTRA_ARGS="--sleep-through-close"`) and a `make paper-stop`.
- [ ] ALG-51 and ALG-50 resolved before any auto-restart is enabled.
