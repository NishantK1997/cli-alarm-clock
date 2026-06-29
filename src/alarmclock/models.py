"""Domain model: the :class:`Alarm` and its recurrence rules.

This module is pure (no IO, no clock). Recurrence is normalized to a *set of
weekdays* (0=Monday .. 6=Sunday); the named presets (daily/weekdays/weekends)
are just sugar over that set, which keeps the scheduler a single algorithm.
An empty day-set means a one-off alarm.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import date, datetime, time
from enum import Enum

from .config import DEFAULT_SNOOZE_MINUTES
from .exceptions import ValidationError

#: Canonical weekday abbreviations, indexed 0=Mon .. 6=Sun (matches datetime.weekday()).
WEEKDAY_NAMES: tuple[str, ...] = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")

_WEEKDAY_INDEX = {name: i for i, name in enumerate(WEEKDAY_NAMES)}
_WEEKDAYS = frozenset(range(0, 5))
_WEEKENDS = frozenset({5, 6})
_EVERYDAY = frozenset(range(0, 7))


class Repeat(Enum):
    """Classification of an alarm's recurrence, derived from its day-set."""

    ONCE = "once"
    DAILY = "daily"
    WEEKDAYS = "weekdays"
    WEEKENDS = "weekends"
    CUSTOM = "custom"


def parse_time(value: str) -> time:
    """Parse ``HH:MM`` (24-hour) into a :class:`datetime.time` (seconds dropped)."""
    text = value.strip()
    for fmt in ("%H:%M", "%H.%M"):
        try:
            parsed = datetime.strptime(text, fmt).time()
        except ValueError:
            continue
        return time(hour=parsed.hour, minute=parsed.minute)
    raise ValidationError(f"Invalid time {value!r}; expected HH:MM (e.g. 07:30).")


def parse_days(spec: str) -> frozenset[int]:
    """Parse a recurrence spec into a normalized weekday set.

    Accepts the presets ``once``/``daily``/``weekdays``/``weekends`` or a
    comma-separated list of weekday abbreviations (``mon,wed,fri``). ``once``
    yields the empty set (a one-off alarm).
    """
    token = spec.strip().lower()
    presets: dict[str, frozenset[int]] = {
        "once": frozenset(),
        "daily": _EVERYDAY,
        "everyday": _EVERYDAY,
        "weekdays": _WEEKDAYS,
        "weekends": _WEEKENDS,
    }
    if token in presets:
        return presets[token]

    days: set[int] = set()
    for raw in token.split(","):
        name = raw.strip()[:3]
        if name not in _WEEKDAY_INDEX:
            raise ValidationError(
                f"Invalid recurrence {spec!r}; use once/daily/weekdays/weekends "
                "or weekday names like 'mon,wed,fri'."
            )
        days.add(_WEEKDAY_INDEX[name])
    if not days:
        raise ValidationError(f"Invalid recurrence {spec!r}; no weekdays given.")
    return frozenset(days)


def repeat_of(days: frozenset[int]) -> Repeat:
    """Classify a weekday set into a :class:`Repeat` value."""
    if not days:
        return Repeat.ONCE
    if days == _EVERYDAY:
        return Repeat.DAILY
    if days == _WEEKDAYS:
        return Repeat.WEEKDAYS
    if days == _WEEKENDS:
        return Repeat.WEEKENDS
    return Repeat.CUSTOM


def describe_days(days: frozenset[int]) -> str:
    """Render a weekday set as a short human-readable label."""
    repeat = repeat_of(days)
    if repeat is not Repeat.CUSTOM:
        return str(repeat.value).capitalize()
    return ", ".join(WEEKDAY_NAMES[i].capitalize() for i in sorted(days))


@dataclass(slots=True)
class Alarm:
    """A single alarm.

    ``days`` empty means one-off; ``date`` optionally pins a one-off to a
    specific calendar day. ``snoozed_until`` and ``last_triggered`` are runtime
    state mutated by the run loop.
    """

    id: str
    time: time
    label: str = ""
    days: frozenset[int] = frozenset()
    date: date | None = None
    enabled: bool = True
    snooze_minutes: int = DEFAULT_SNOOZE_MINUTES
    created_at: datetime = field(default_factory=datetime.now)
    snoozed_until: datetime | None = None
    last_triggered: datetime | None = None

    def __post_init__(self) -> None:
        if self.snooze_minutes <= 0:
            raise ValidationError("snooze_minutes must be a positive integer.")
        if self.date is not None and self.days:
            raise ValidationError("A recurring alarm cannot also pin an explicit date.")

    @property
    def repeat(self) -> Repeat:
        return repeat_of(self.days)

    @property
    def is_one_off(self) -> bool:
        return not self.days

    @property
    def is_snoozed(self) -> bool:
        return self.snoozed_until is not None

    def with_snooze(self, until: datetime) -> Alarm:
        """Return a copy snoozed until ``until``."""
        return replace(self, snoozed_until=until)

    def cleared(self, *, last_triggered: datetime | None = None) -> Alarm:
        """Return a copy with snooze cleared and one-offs disabled after firing."""
        return replace(
            self,
            snoozed_until=None,
            last_triggered=last_triggered if last_triggered is not None else self.last_triggered,
            enabled=False if self.is_one_off else self.enabled,
        )
