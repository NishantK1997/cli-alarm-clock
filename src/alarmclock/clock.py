"""Clock abstraction.

Time is an external dependency. Routing every "what time is it?" through a
:class:`Clock` keeps scheduling logic pure and lets tests inject a fixed or
scripted time instead of sleeping or depending on the wall clock.
"""

from __future__ import annotations

from datetime import datetime
from typing import Protocol


class Clock(Protocol):
    """Minimal time source used by the scheduler and runner."""

    def now(self) -> datetime:
        """Return the current local time as a naive ``datetime``."""
        ...


class SystemClock:
    """Real clock backed by the system wall clock (local time)."""

    def now(self) -> datetime:
        return datetime.now()


class FixedClock:
    """Test clock that returns a controllable instant."""

    def __init__(self, moment: datetime) -> None:
        self._moment = moment

    def now(self) -> datetime:
        return self._moment

    def set(self, moment: datetime) -> None:
        self._moment = moment
