import io
from datetime import datetime, time, timedelta
from pathlib import Path

from alarmclock.clock import FixedClock
from alarmclock.models import Alarm
from alarmclock.ringer import RingChoice
from alarmclock.runner import Runner
from alarmclock.service import AlarmManager
from alarmclock.storage import JsonStore

DAILY = frozenset(range(7))
NOW = datetime(2030, 1, 2, 7, 0, 0)  # Wednesday 07:00


class ScriptedRinger:
    """Test double: returns a preset choice and records what it rang."""

    def __init__(self, choice: RingChoice) -> None:
        self.choice = choice
        self.rung: list[str] = []

    def ring(self, alarm: Alarm) -> RingChoice:
        self.rung.append(alarm.id)
        return self.choice


def _runner(manager: AlarmManager, ringer: ScriptedRinger) -> Runner:
    return Runner(manager, ringer, clock=FixedClock(NOW), out=io.StringIO(), sleep=lambda _s: None)


def _manager(tmp_path: Path) -> AlarmManager:
    return AlarmManager(JsonStore(tmp_path / "alarms.json"), clock=FixedClock(NOW))


def test_tick_skips_when_nothing_due(tmp_path: Path) -> None:
    manager = _manager(tmp_path)
    manager.add(at=time(8, 0), days=DAILY)
    ringer = ScriptedRinger(RingChoice.DISMISS)
    assert _runner(manager, ringer).tick() == 0
    assert ringer.rung == []


def test_tick_rings_and_dismisses_recurring(tmp_path: Path) -> None:
    manager = _manager(tmp_path)
    added = manager.add(at=time(7, 0), days=DAILY)
    ringer = ScriptedRinger(RingChoice.DISMISS)

    assert _runner(manager, ringer).tick() == 1
    assert ringer.rung == [added.id]

    updated = manager.get(added.id)
    assert updated.enabled is True  # recurring stays armed
    assert updated.last_triggered == NOW
    assert updated.snoozed_until is None


def test_tick_snoozes(tmp_path: Path) -> None:
    manager = _manager(tmp_path)
    added = manager.add(at=time(7, 0), days=DAILY, snooze_minutes=9)
    ringer = ScriptedRinger(RingChoice.SNOOZE)

    _runner(manager, ringer).tick()

    assert manager.get(added.id).snoozed_until == NOW + timedelta(minutes=9)


def test_already_triggered_does_not_refire(tmp_path: Path) -> None:
    manager = _manager(tmp_path)
    manager.add(at=time(7, 0), days=DAILY)
    ringer = ScriptedRinger(RingChoice.DISMISS)
    runner = _runner(manager, ringer)

    assert runner.tick() == 1
    assert runner.tick() == 0  # same minute, already fired


def test_run_with_iterations_terminates(tmp_path: Path) -> None:
    manager = _manager(tmp_path)
    manager.add(at=time(7, 0), days=DAILY)
    ringer = ScriptedRinger(RingChoice.DISMISS)
    runner = _runner(manager, ringer)

    runner.run(iterations=3)

    assert ringer.rung  # rang at least once, then settled without raising
