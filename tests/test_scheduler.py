from datetime import date, datetime, time, timedelta

from alarmclock.models import Alarm
from alarmclock.scheduler import due_alarms, is_due, next_occurrence, next_wakeup

# A fixed reference: Wednesday 2030-01-02, 06:00:00 (weekday 2).
NOW = datetime(2030, 1, 2, 6, 0, 0)


def alarm(**kw: object) -> Alarm:
    base: dict[str, object] = {"id": "a", "time": time(7, 0)}
    base.update(kw)
    return Alarm(**base)  # type: ignore[arg-type]


class TestNextOccurrence:
    def test_disabled_has_none(self) -> None:
        assert next_occurrence(alarm(enabled=False), NOW) is None

    def test_snooze_takes_precedence(self) -> None:
        snooze = NOW + timedelta(minutes=5)
        a = alarm(days=frozenset({0, 1, 2, 3, 4}), snoozed_until=snooze)
        assert next_occurrence(a, NOW) == snooze

    def test_past_snooze_is_ignored(self) -> None:
        a = alarm(snoozed_until=NOW - timedelta(minutes=1))
        # falls through to the one-off schedule (today 07:00)
        assert next_occurrence(a, NOW) == datetime(2030, 1, 2, 7, 0)

    def test_one_off_later_today(self) -> None:
        assert next_occurrence(alarm(time=time(7, 0)), NOW) == datetime(2030, 1, 2, 7, 0)

    def test_one_off_rolls_to_tomorrow(self) -> None:
        assert next_occurrence(alarm(time=time(5, 0)), NOW) == datetime(2030, 1, 3, 5, 0)

    def test_one_off_with_future_date(self) -> None:
        a = alarm(time=time(9, 0), date=date(2030, 1, 10))
        assert next_occurrence(a, NOW) == datetime(2030, 1, 10, 9, 0)

    def test_one_off_with_past_date_is_none(self) -> None:
        a = alarm(time=time(9, 0), date=date(2029, 1, 1))
        assert next_occurrence(a, NOW) is None

    def test_recurring_same_day_when_time_ahead(self) -> None:
        a = alarm(time=time(7, 0), days=frozenset({2}))  # Wednesday
        assert next_occurrence(a, NOW) == datetime(2030, 1, 2, 7, 0)

    def test_recurring_skips_to_next_matching_day(self) -> None:
        # only Mondays (0); from Wed -> next Monday is 2030-01-07
        a = alarm(time=time(7, 0), days=frozenset({0}))
        assert next_occurrence(a, NOW) == datetime(2030, 1, 7, 7, 0)

    def test_recurring_today_time_passed_rolls_a_week(self) -> None:
        # Wednesday-only alarm at 05:00, already past today -> next Wednesday
        a = alarm(time=time(5, 0), days=frozenset({2}))
        assert next_occurrence(a, NOW) == datetime(2030, 1, 9, 5, 0)


class TestIsDue:
    def test_due_exactly_at_time(self) -> None:
        at_seven = datetime(2030, 1, 2, 7, 0, 0)
        assert is_due(alarm(time=time(7, 0)), at_seven) is True

    def test_not_due_before_time(self) -> None:
        assert is_due(alarm(time=time(7, 0)), NOW) is False

    def test_due_within_grace_window(self) -> None:
        now = datetime(2030, 1, 2, 7, 1, 0)  # 60s late
        assert is_due(alarm(time=time(7, 0)), now, grace_seconds=120) is True

    def test_not_due_past_grace(self) -> None:
        now = datetime(2030, 1, 2, 7, 5, 0)  # 5 min late
        assert is_due(alarm(time=time(7, 0)), now, grace_seconds=120) is False

    def test_not_due_if_already_triggered(self) -> None:
        at_seven = datetime(2030, 1, 2, 7, 0, 0)
        a = alarm(time=time(7, 0), last_triggered=at_seven)
        assert is_due(a, at_seven) is False

    def test_snooze_becomes_due(self) -> None:
        snooze = datetime(2030, 1, 2, 7, 9, 0)
        a = alarm(time=time(7, 0), snoozed_until=snooze, last_triggered=datetime(2030, 1, 2, 7, 0))
        assert is_due(a, snooze) is True

    def test_disabled_not_due(self) -> None:
        at_seven = datetime(2030, 1, 2, 7, 0, 0)
        assert is_due(alarm(time=time(7, 0), enabled=False), at_seven) is False

    def test_recurring_due_on_matching_day(self) -> None:
        at_seven = datetime(2030, 1, 2, 7, 0, 0)  # Wednesday
        a = alarm(time=time(7, 0), days=frozenset({2}))
        assert is_due(a, at_seven) is True

    def test_recurring_not_due_on_other_day(self) -> None:
        at_seven = datetime(2030, 1, 2, 7, 0, 0)  # Wednesday
        a = alarm(time=time(7, 0), days=frozenset({0}))  # Mondays only
        assert is_due(a, at_seven) is False


class TestDueAlarmsAndWakeup:
    def test_due_alarms_filters(self) -> None:
        at_seven = datetime(2030, 1, 2, 7, 0, 0)
        due = alarm(id="due", time=time(7, 0))
        not_due = alarm(id="later", time=time(8, 0))
        result = due_alarms([due, not_due], at_seven)
        assert [a.id for a in result] == ["due"]

    def test_next_wakeup_picks_soonest(self) -> None:
        a1 = alarm(id="a1", time=time(7, 0))
        a2 = alarm(id="a2", time=time(6, 30))
        assert next_wakeup([a1, a2], NOW) == datetime(2030, 1, 2, 6, 30)

    def test_next_wakeup_none_when_no_alarms(self) -> None:
        assert next_wakeup([], NOW) is None

    def test_next_wakeup_ignores_disabled(self) -> None:
        a = alarm(id="off", time=time(6, 30), enabled=False)
        assert next_wakeup([a], NOW) is None
