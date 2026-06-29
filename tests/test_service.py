from datetime import datetime, time
from pathlib import Path

import pytest

from alarmclock.clock import FixedClock
from alarmclock.exceptions import AlarmNotFoundError, ValidationError
from alarmclock.service import AlarmManager
from alarmclock.storage import JsonStore

NOW = datetime(2030, 1, 2, 6, 0, 0)  # Wednesday 06:00


@pytest.fixture
def manager(tmp_path: Path) -> AlarmManager:
    return AlarmManager(JsonStore(tmp_path / "alarms.json"), clock=FixedClock(NOW))


class TestAdd:
    def test_add_persists_and_returns(self, manager: AlarmManager) -> None:
        alarm = manager.add(at=time(7, 0), label="Wake")
        assert alarm.label == "Wake"
        assert [a.id for a in manager.list_alarms()] == [alarm.id]

    def test_ids_are_unique(self, manager: AlarmManager) -> None:
        ids = {manager.add(at=time(7, 0)).id for _ in range(20)}
        assert len(ids) == 20

    def test_one_off_resolves_to_today_when_future(self, manager: AlarmManager) -> None:
        alarm = manager.add(at=time(7, 0))  # 07:00 > 06:00 -> today
        assert alarm.date == NOW.date()

    def test_one_off_resolves_to_tomorrow_when_past(self, manager: AlarmManager) -> None:
        alarm = manager.add(at=time(5, 0))  # 05:00 < 06:00 -> tomorrow
        assert alarm.date == datetime(2030, 1, 3, 5, 0).date()

    def test_recurring_keeps_no_date(self, manager: AlarmManager) -> None:
        alarm = manager.add(at=time(7, 0), days=frozenset({0, 1, 2, 3, 4}))
        assert alarm.date is None

    def test_list_is_sorted_by_time(self, manager: AlarmManager) -> None:
        manager.add(at=time(9, 0), label="b")
        manager.add(at=time(7, 0), label="a")
        assert [a.time for a in manager.list_alarms()] == [time(7, 0), time(9, 0)]


class TestResolveRemoveToggle:
    def test_remove_by_full_id(self, manager: AlarmManager) -> None:
        alarm = manager.add(at=time(7, 0))
        manager.remove(alarm.id)
        assert manager.list_alarms() == []

    def test_get_by_prefix(self, manager: AlarmManager) -> None:
        alarm = manager.add(at=time(7, 0))
        assert manager.get(alarm.id[:3]).id == alarm.id

    def test_missing_id_raises(self, manager: AlarmManager) -> None:
        with pytest.raises(AlarmNotFoundError):
            manager.get("doesnotexist")

    def test_ambiguous_prefix_raises(self, manager: AlarmManager, monkeypatch) -> None:  # type: ignore[no-untyped-def]
        ids = iter(["abc111", "abc222"])
        monkeypatch.setattr(manager, "_unique_id", lambda _alarms: next(ids))
        manager.add(at=time(7, 0))
        manager.add(at=time(8, 0))
        with pytest.raises(ValidationError):
            manager.get("abc")

    def test_set_enabled_toggles(self, manager: AlarmManager) -> None:
        alarm = manager.add(at=time(7, 0))
        manager.set_enabled(alarm.id, False)
        assert manager.get(alarm.id).enabled is False
        manager.set_enabled(alarm.id, True)
        assert manager.get(alarm.id).enabled is True


class TestRuntimeTransitions:
    def test_snooze_sets_until(self, manager: AlarmManager) -> None:
        alarm = manager.add(at=time(7, 0))
        until = datetime(2030, 1, 2, 7, 9)
        updated = manager.snooze(alarm.id, until)
        assert updated.snoozed_until == until
        assert manager.get(alarm.id).snoozed_until == until

    def test_dismiss_one_off_disables(self, manager: AlarmManager) -> None:
        alarm = manager.add(at=time(7, 0))
        fired = datetime(2030, 1, 2, 7, 0)
        updated = manager.dismiss(alarm.id, fired)
        assert updated.enabled is False
        assert updated.last_triggered == fired
        assert updated.snoozed_until is None

    def test_dismiss_recurring_keeps_enabled(self, manager: AlarmManager) -> None:
        alarm = manager.add(at=time(7, 0), days=frozenset({2}))
        updated = manager.dismiss(alarm.id, datetime(2030, 1, 2, 7, 0))
        assert updated.enabled is True
