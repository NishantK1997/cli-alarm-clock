from datetime import date, datetime, time
from pathlib import Path

import pytest

from alarmclock.exceptions import StorageError
from alarmclock.models import Alarm
from alarmclock.storage import JsonStore, alarm_from_dict, alarm_to_dict


def _sample_alarm() -> Alarm:
    return Alarm(
        id="abc123",
        time=time(7, 30),
        label="Standup",
        days=frozenset({0, 1, 2, 3, 4}),
        enabled=True,
        snooze_minutes=5,
        created_at=datetime(2030, 1, 1, 12, 0, 0),
        snoozed_until=datetime(2030, 1, 2, 7, 35),
        last_triggered=datetime(2030, 1, 1, 7, 30),
    )


class TestSerialization:
    def test_roundtrip_recurring(self) -> None:
        alarm = _sample_alarm()
        assert alarm_from_dict(alarm_to_dict(alarm)) == alarm

    def test_roundtrip_one_off_with_date(self) -> None:
        alarm = Alarm(id="x", time=time(6, 0), date=date(2030, 6, 1))
        assert alarm_from_dict(alarm_to_dict(alarm)) == alarm

    def test_malformed_record_raises(self) -> None:
        with pytest.raises(StorageError):
            alarm_from_dict({"id": "x"})  # missing required 'time'


class TestJsonStore:
    def test_load_missing_returns_empty(self, tmp_path: Path) -> None:
        store = JsonStore(tmp_path / "nope" / "alarms.json")
        assert store.load() == []

    def test_save_then_load_roundtrip(self, tmp_path: Path) -> None:
        store = JsonStore(tmp_path / "alarms.json")
        alarms = [_sample_alarm(), Alarm(id="x2", time=time(9, 0))]
        store.save(alarms)
        assert store.load() == alarms

    def test_save_creates_parent_dirs(self, tmp_path: Path) -> None:
        store = JsonStore(tmp_path / "deep" / "nested" / "alarms.json")
        store.save([_sample_alarm()])
        assert store.path.exists()

    def test_save_is_atomic_no_leftover_temp(self, tmp_path: Path) -> None:
        store = JsonStore(tmp_path / "alarms.json")
        store.save([_sample_alarm()])
        leftovers = list(tmp_path.glob(".alarms-*.tmp"))
        assert leftovers == []

    def test_corrupt_file_raises(self, tmp_path: Path) -> None:
        path = tmp_path / "alarms.json"
        path.write_text("{ not valid json", encoding="utf-8")
        with pytest.raises(StorageError):
            JsonStore(path).load()

    def test_overwrite_replaces_contents(self, tmp_path: Path) -> None:
        store = JsonStore(tmp_path / "alarms.json")
        store.save([_sample_alarm()])
        store.save([Alarm(id="only", time=time(8, 0))])
        loaded = store.load()
        assert [a.id for a in loaded] == ["only"]
