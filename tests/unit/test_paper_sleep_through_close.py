"""``PaperSession`` sleeps until the next open instead of polling a shut venue (ALG-52)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from trading.broker import SimulatedBroker
from trading.clock import FakeClock
from trading.data.fake import FakeAdapter
from trading.engine import STOP_SILENCE_TOLERANCE, Engine, PaperSession
from trading.strategies.buy_and_hold import BuyAndHold
from trading.types import Bar, Portfolio

START = datetime(2024, 1, 5, 21, 0, tzinfo=UTC)  # a Friday after the close
OPEN = datetime(2024, 1, 8, 14, 30, tzinfo=UTC)  # the Monday open


class _EmptyFeed:
    """A feed that never reveals a bar, like a shut venue."""

    def poll(self, symbols: list[str], lookback: int) -> list[object]:
        return []


def _session(clock: FakeClock, next_open: object) -> PaperSession:
    engine = Engine(FakeAdapter([]), SimulatedBroker(Portfolio(cash=1_000.0)))
    return PaperSession(
        engine,
        BuyAndHold(),
        ["AAA"],
        _EmptyFeed(),  # type: ignore[arg-type]
        clock,
        poll_interval=timedelta(minutes=5),
        warmup=False,
        next_open=next_open,  # type: ignore[arg-type]
    )


def test_shut_venue_sleeps_to_the_open_after_two_quiet_polls() -> None:
    clock = FakeClock(START)
    session = _session(clock, lambda: OPEN if clock.now() < OPEN else None)
    session.run(max_empty_polls=3, max_polls=6)
    assert OPEN in clock.sleep_calls
    # The first shut poll never slept to the open: the closing bar may still land.
    assert clock.sleep_calls.index(OPEN) >= 1


def test_without_the_hook_the_session_stops_on_silence_as_before() -> None:
    clock = FakeClock(START)
    session = _session(clock, None)
    session.run(max_empty_polls=3, max_polls=50)
    assert session.stop is not None and session.stop.reason == STOP_SILENCE_TOLERANCE
    assert OPEN not in clock.sleep_calls


def test_open_venue_silence_still_ends_the_session() -> None:
    # An open venue with no bars is a data outage, not a closed market.
    clock = FakeClock(START)
    session = _session(clock, lambda: None)
    session.run(max_empty_polls=3, max_polls=50)
    assert session.stop is not None and session.stop.reason == STOP_SILENCE_TOLERANCE


def test_a_failing_venue_clock_falls_back_to_polling() -> None:
    def boom() -> datetime | None:
        raise RuntimeError("clock endpoint down")

    clock = FakeClock(START)
    session = _session(clock, boom)
    session.run(max_empty_polls=3, max_polls=50)
    assert session.stop is not None and session.stop.reason == STOP_SILENCE_TOLERANCE


def test_sleeping_resets_the_silence_count() -> None:
    clock = FakeClock(START)
    session = _session(clock, lambda: OPEN if clock.now() < OPEN else None)
    # 2 shut polls -> sleep to open (count reset) -> open + silent -> eventually stops
    # on silence only *after* the open, not before.
    session.run(max_empty_polls=3, max_polls=50)
    assert session.stop is not None and session.stop.reason == STOP_SILENCE_TOLERANCE
    assert clock.now() >= OPEN


def test_flag_requires_live_and_alpaca_broker(tmp_path) -> None:  # type: ignore[no-untyped-def]
    from typer.testing import CliRunner

    from trading.cli import app

    result = CliRunner().invoke(
        app,
        ["paper", "--strategy", "sma_crossover", "--symbols", "AAA", "--source", "synthetic",
         "--sleep-through-close", "--out", str(tmp_path), "--from", "2021-01-01",
         "--to", "2021-03-01"],
    )  # fmt: skip
    assert result.exit_code == 2
    assert "--sleep-through-close needs --live" in result.output


class _WakeFeed:
    """Empty while the venue is shut; on the first poll after the open it reveals the
    bars that completed before the open (pre-market) together with the first real one."""

    def __init__(self, clock: FakeClock) -> None:
        self._clock = clock

    def poll(self, symbols: list[str], lookback: int) -> list[tuple[datetime, dict[str, Bar]]]:
        if self._clock.now() < OPEN:
            return []
        stamps = [OPEN - timedelta(minutes=90), OPEN - timedelta(minutes=5), OPEN]
        return [(t, {"AAA": Bar("AAA", t, 100.0, 101.0, 99.0, 100.0, 1_000)}) for t in stamps]


class _Recorder:
    def __init__(self) -> None:
        self.seen: list[datetime] = []

    def on_bar(self, ts: datetime, bars: dict[str, Bar], context: object) -> list[object]:
        self.seen.append(ts)
        return []


def test_bars_that_completed_while_shut_are_history_not_trades() -> None:
    """ALG-112: waking at the open must not act on pre-open bars (they trade stale prices)."""
    clock = FakeClock(START)
    engine = Engine(FakeAdapter([]), SimulatedBroker(Portfolio(cash=1_000.0)))
    strategy = _Recorder()
    session = PaperSession(
        engine,
        strategy,  # type: ignore[arg-type]
        ["AAA"],
        _WakeFeed(clock),  # type: ignore[arg-type]
        clock,
        poll_interval=timedelta(minutes=5),
        warmup=False,
        next_open=lambda: OPEN if clock.now() < OPEN else None,
    )
    session.run(max_new_bars=1, max_empty_polls=6, max_polls=20)
    assert strategy.seen == [OPEN]
    # ...but they are still in the history the strategy will look back over.
    history = session.state.history["AAA"]
    assert [b.ts for b in history][:2] == [
        OPEN - timedelta(minutes=90),
        OPEN - timedelta(minutes=5),
    ]
