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

## Account setup (ALG-113)

Use a **cash account**: margin multiplier 1, shorting off. A margin account lets the
broker fill buys the engine's own model rejects for cash. On 2026-12-21 three equity buys
(GOOGL, AMZN, AAPL) filled that way and cash went to -$2,117, which a live $500-$1,000
account would have refused, so the paper result flattered it. `make paper-preflight` now
fails on a margin or shorting-enabled account (`buying power` line), and the divergence
report opens its verdict with a `FAILURE` line if the venue ever fills an order the model
rejected. The `crypto` paper account (created 2026-12-28, $1,000) reports multiplier 1 and
shorting off. Alpaca sets this when the account is created, so a fresh account is the fix
for a margin one.

The one other 12-21 divergence, a COST sell the model said it did not hold, was most
likely a measurement artifact (inferred from the row timestamps, not reproduced): the
sell was parked overnight and the venue filled it at 13:30, before the first bar the model
could price COST on (14:30), so the model replayed it against a book the live fill had
already emptied. The live side did what it should.

## Running a session

Use the existing, tested path: `make paper-preflight`, then `make paper-live`
(tmux, else setsid), and `make paper-stop` (SIGTERM). Crypto:
`make paper-live PAPER_MARKET=crypto PAPER_SYMBOLS=@crypto10` (see
`crypto-divergence-run.md`). Never overlap two live sessions on the one paper account.

## Automatic restart (ALG-51, ADR-0091)

`deploy/systemd/trading-paper.service` is a systemd **user** unit (lingering is on, so it
survives logout). It runs `scripts/paper_session.sh run`, which becomes the session via
`exec` into a fresh `--out`, so a restart never overwrites the crashed run's artifacts
(ADR-0048 truncates `fill_divergence.csv` at start).

| Session ends with | systemd does |
|---|---|
| exit 0: SIGTERM, silence tolerance, bar limit | nothing, it is finished, not crashed |
| exit 2: bad flags | nothing, retrying cannot help |
| anything else (crash, kill) | restart after 60s, at most 3 starts per hour, then stay failed |

A restarted session warms up again, rebuilds its book from the account, and **adopts any
order the venue is still working** (ADR-0091), so it does not send that order twice.

Install and operate (nothing here is enabled by the repo):

```bash
mkdir -p ~/.config/systemd/user
ln -s ~/projects/algorithmic-trading/deploy/systemd/trading-paper.service ~/.config/systemd/user/
systemctl --user daemon-reload
# optional non-secret overrides, one per line: PAPER_SYMBOLS=..., PAPER_MARKET=crypto
$EDITOR ~/.config/trading-paper.env
systemctl --user start trading-paper     # or `enable --now` to survive reboots
make paper-status                        # journal tail + artifacts
make paper-stop                          # systemctl stop -> SIGTERM -> finalizes
journalctl --user -u trading-paper -f
```

`paper_session.sh launch` and `run` both refuse to start while a live session for the same
market is running, so the unit and a tmux session cannot overlap. Stop the tmux one first.

Known gaps, not solved by the supervisor:

- **A restart clears the drawdown halt latch** (ADR-0013): peak equity restarts from the
  current account. A crash after a halt trades again.
- **A silence stop (an open venue with no bars for an hour) is exit 0**, so the unit stays
  down until someone starts it. That is deliberate: it is a data outage, not a crash.
- A divergence report spanning a restart has one file per start, and the adopted order's
  fill appears as an unmatched live fill.
- The divergence report cannot see the crypto fee.

## Dashboard (ALG-110)

`deploy/systemd/trading-dashboard.service` keeps the read-only dashboard up on
`http://127.0.0.1:8000` (loopback only), pointed at `results/paper`: one tab per market, earlier
runs under Finished runs. It runs the venv's `trading` directly, so it never syncs the
environment while a session is live, and it restarts itself if it dies.

```bash
ln -s ~/projects/algorithmic-trading/deploy/systemd/trading-dashboard.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now trading-dashboard
journalctl --user -u trading-dashboard -f
```

It needs the `dashboard` extra in the venv (`uv sync --extra dashboard`, with the other extras
you use; never a bare sync under a live session). Liveness lamps read `/proc`, so run it on the
same machine as the sessions.

## Done when (ALG-53)

- [ ] Sleep targets masked (command above, run by the owner).
- [ ] Alpaca paper keys stored in Dopbase (`dopbase secret list` shows both names).
- [ ] One full supervised session survives an overnight run (try `PAPER_EXTRA_ARGS="--sleep-through-close"`) and a `make paper-stop`.
- [ ] ALG-51 and ALG-50 resolved before any auto-restart is enabled.
