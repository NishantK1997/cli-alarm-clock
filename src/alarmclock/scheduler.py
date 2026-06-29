"""Scheduling logic: when does an alarm ring?

All functions here are pure -- they take the alarm(s) and an explicit ``now`` and
return values, never touching the wall clock or sleeping. That makes every timing
branch deterministically testable via an injected time.

Two distinct notions of "when":

* :func:`next_occurrence` -- the next ring strictly **in the future**; used for the
  ``list`` display and to size the run loop's sleep (:func:`next_wakeup`).
* :func:`due_alarms` -- alarms that should ring **right now**, using the most recent
  obligation (snooze or scheduled time) plus a grace window and a ``last_triggered``
  guard so each occurrence fires exactly once.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from .config import DUE_GRACE_SECONDS
from .models import Alarm

_SEARCH_HORIZON_DAYS = 8  # any weekday recurs within 7 days; 8 is a safe inclusive bound


def next_occurrence(alarm: Alarm, now: datetime) -> datetime | None:
    """Return the next time the alarm will ring after ``now``, or None.

    Snooze takes precedence while pending. Disabled alarms never occur. One-off
    alarms whose instant has fully passed return None.
    """
    if not alarm.enabled:
        return None
    if alarm.snoozed_until is not None and alarm.snoozed_until > now:
        return alarm.snoozed_until
    if alarm.days:
        return _next_recurring(alarm, now)
    return _next_one_off(alarm, now)


def _next_recurring(alarm: Alarm, now: datetime) -> datetime:
    for offset in range(_SEARCH_HORIZON_DAYS):
        day = (now + timedelta(days=offset)).date()
        if day.weekday() in alarm.days:
            candidate = datetime.combine(day, alarm.time)
            if candidate > now:
                return candidate
    # Unreachable in practice: a matching weekday always exists within 7 days.
    raise AssertionError("no recurring occurrence found within horizon")


def _next_one_off(alarm: Alarm, now: datetime) -> datetime | None:
    if alarm.date is not None:
        candidate = datetime.combine(alarm.date, alarm.time)
        return candidate if candidate > now else None
    today = datetime.combine(now.date(), alarm.time)
    return today if today > now else today + timedelta(days=1)


def _current_obligation(alarm: Alarm, now: datetime) -> datetime | None:
    """The ring instant the alarm currently owes: snooze, or most recent schedule."""
    if alarm.snoozed_until is not None:
        return alarm.snoozed_until
    if alarm.days:
        for offset in range(_SEARCH_HORIZON_DAYS):
            day = (now - timedelta(days=offset)).date()
            if day.weekday() in alarm.days:
                candidate = datetime.combine(day, alarm.time)
                if candidate <= now:
                    return candidate
        return None
    if alarm.date is not None:
        return datetime.combine(alarm.date, alarm.time)
    return datetime.combine(now.date(), alarm.time)


def is_due(alarm: Alarm, now: datetime, grace_seconds: int = DUE_GRACE_SECONDS) -> bool:
    """Whether ``alarm`` should ring at ``now``.

    True when the alarm is enabled, its current obligation lies within
    ``[now - grace, now]``, and that obligation has not already been triggered.
    """
    if not alarm.enabled:
        return False
    obligation = _current_obligation(alarm, now)
    if obligation is None or obligation > now:
        return False
    if now - obligation > timedelta(seconds=grace_seconds):
        return False
    return not (alarm.last_triggered is not None and alarm.last_triggered >= obligation)


def due_alarms(
    alarms: list[Alarm], now: datetime, grace_seconds: int = DUE_GRACE_SECONDS
) -> list[Alarm]:
    """Return all alarms due at ``now`` (see :func:`is_due`)."""
    return [alarm for alarm in alarms if is_due(alarm, now, grace_seconds)]


def next_wakeup(alarms: list[Alarm], now: datetime) -> datetime | None:
    """Earliest future occurrence across all alarms, for sizing the loop's sleep."""
    upcoming = [
        occurrence for alarm in alarms if (occurrence := next_occurrence(alarm, now)) is not None
    ]
    return min(upcoming) if upcoming else None
