from datetime import date, datetime, time

import pytest

from alarmclock.exceptions import ValidationError
from alarmclock.models import (
    Alarm,
    Repeat,
    describe_days,
    parse_days,
    parse_time,
    repeat_of,
)


class TestParseTime:
    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            ("07:30", time(7, 30)),
            ("00:00", time(0, 0)),
            ("23:59", time(23, 59)),
            (" 9:05 ", time(9, 5)),
            ("9.05", time(9, 5)),
        ],
    )
    def test_valid(self, value: str, expected: time) -> None:
        assert parse_time(value) == expected

    @pytest.mark.parametrize("value", ["7", "24:00", "12:60", "noon", "", "12:30:00"])
    def test_invalid(self, value: str) -> None:
        with pytest.raises(ValidationError):
            parse_time(value)


class TestParseDays:
    @pytest.mark.parametrize(
        ("spec", "expected"),
        [
            ("once", frozenset()),
            ("daily", frozenset(range(7))),
            ("weekdays", frozenset({0, 1, 2, 3, 4})),
            ("weekends", frozenset({5, 6})),
            ("mon,wed,fri", frozenset({0, 2, 4})),
            ("Mon, Sun", frozenset({0, 6})),
            ("tuesday", frozenset({1})),
        ],
    )
    def test_valid(self, spec: str, expected: frozenset[int]) -> None:
        assert parse_days(spec) == expected

    @pytest.mark.parametrize("spec", ["funday", "mon,xyz", "", ","])
    def test_invalid(self, spec: str) -> None:
        with pytest.raises(ValidationError):
            parse_days(spec)


class TestRepeatClassification:
    def test_repeat_of(self) -> None:
        assert repeat_of(frozenset()) is Repeat.ONCE
        assert repeat_of(frozenset(range(7))) is Repeat.DAILY
        assert repeat_of(frozenset({0, 1, 2, 3, 4})) is Repeat.WEEKDAYS
        assert repeat_of(frozenset({5, 6})) is Repeat.WEEKENDS
        assert repeat_of(frozenset({0, 2})) is Repeat.CUSTOM

    def test_describe_days(self) -> None:
        assert describe_days(frozenset()) == "Once"
        assert describe_days(frozenset(range(7))) == "Daily"
        assert describe_days(frozenset({0, 2, 4})) == "Mon, Wed, Fri"


class TestAlarm:
    def test_defaults_and_properties(self) -> None:
        alarm = Alarm(id="x1", time=time(7, 0))
        assert alarm.is_one_off is True
        assert alarm.repeat is Repeat.ONCE
        assert alarm.enabled is True
        assert alarm.is_snoozed is False

    def test_recurring_is_not_one_off(self) -> None:
        alarm = Alarm(id="x1", time=time(7, 0), days=frozenset({0, 1}))
        assert alarm.is_one_off is False
        assert alarm.repeat is Repeat.CUSTOM

    def test_rejects_nonpositive_snooze(self) -> None:
        with pytest.raises(ValidationError):
            Alarm(id="x1", time=time(7, 0), snooze_minutes=0)

    def test_rejects_date_with_recurrence(self) -> None:
        with pytest.raises(ValidationError):
            Alarm(id="x1", time=time(7, 0), days=frozenset({0}), date=date(2030, 1, 1))

    def test_with_snooze_is_immutable(self) -> None:
        alarm = Alarm(id="x1", time=time(7, 0))
        snoozed = alarm.with_snooze(datetime(2030, 1, 1, 7, 9))
        assert alarm.snoozed_until is None
        assert snoozed.snoozed_until == datetime(2030, 1, 1, 7, 9)

    def test_cleared_disables_one_off_only(self) -> None:
        fired_at = datetime(2030, 1, 1, 7, 0)
        one_off = Alarm(id="x1", time=time(7, 0)).cleared(last_triggered=fired_at)
        assert one_off.enabled is False
        assert one_off.last_triggered == fired_at

        recurring = Alarm(id="x2", time=time(7, 0), days=frozenset({0})).cleared(
            last_triggered=fired_at
        )
        assert recurring.enabled is True
