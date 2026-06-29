"""Typed exception hierarchy for alarmclock.

A single root (:class:`AlarmClockError`) lets the CLI catch all expected
failures at the top level, print a concise message, and exit non-zero, while
still letting genuinely unexpected errors propagate (and surface a traceback
under ``--debug``).
"""

from __future__ import annotations


class AlarmClockError(Exception):
    """Base class for all expected, user-facing errors."""


class AlarmNotFoundError(AlarmClockError):
    """Raised when an operation references an alarm id that does not exist."""

    def __init__(self, alarm_id: str) -> None:
        super().__init__(f"No alarm found with id {alarm_id!r}.")
        self.alarm_id = alarm_id


class StorageError(AlarmClockError):
    """Raised when the alarm store cannot be read or written."""


class ValidationError(AlarmClockError):
    """Raised when user-supplied input fails validation."""
