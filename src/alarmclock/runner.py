"""The ``run`` loop: watch the clock and ring due alarms.

Wiring only -- all timing decisions live in :mod:`scheduler`, all persistence in
:class:`~alarmclock.service.AlarmManager`, and all IO in the injected
:class:`~alarmclock.ringer.Ringer`/clock/sleep. That keeps the loop itself thin
and unit-testable: :meth:`Runner.tick` runs exactly one poll-and-ring pass.
"""

from __future__ import annotations

import sys
import time as _time
from collections.abc import Callable
from datetime import timedelta
from typing import TextIO

from .clock import Clock, SystemClock
from .config import DUE_GRACE_SECONDS, MAX_TICK_SECONDS
from .models import Alarm
from .ringer import RingChoice, Ringer
from .scheduler import due_alarms, next_wakeup
from .service import AlarmManager


class Runner:
    def __init__(
        self,
        manager: AlarmManager,
        ringer: Ringer,
        clock: Clock | None = None,
        *,
        out: TextIO | None = None,
        sleep: Callable[[float], None] = _time.sleep,
        max_tick: float = MAX_TICK_SECONDS,
        grace_seconds: int = DUE_GRACE_SECONDS,
    ) -> None:
        self._manager = manager
        self._ringer = ringer
        self._clock = clock or SystemClock()
        self._out = out if out is not None else sys.stdout
        self._sleep = sleep
        self._max_tick = max_tick
        self._grace = grace_seconds

    def tick(self) -> int:
        """Run one poll: ring every due alarm and apply its outcome.

        Returns the number of alarms that rang in this pass.
        """
        now = self._clock.now()
        due = due_alarms(self._manager.list_alarms(), now, self._grace)
        for alarm in due:
            choice = self._ringer.ring(alarm)
            fired_at = self._clock.now()
            if choice is RingChoice.SNOOZE:
                until = fired_at + timedelta(minutes=alarm.snooze_minutes)
                self._manager.snooze(alarm.id, until)
                self._println(f"Snoozed {self._name(alarm)} until {until:%H:%M}.")
            else:
                self._manager.dismiss(alarm.id, fired_at)
                self._println(f"Dismissed {self._name(alarm)}.")
        return len(due)

    def run(self, *, iterations: int | None = None) -> None:
        """Loop forever (or for a fixed number of ``iterations`` in tests)."""
        self._announce()
        count = 0
        while iterations is None or count < iterations:
            self.tick()
            self._sleep(self._next_sleep())
            count += 1

    def _next_sleep(self) -> float:
        now = self._clock.now()
        wake = next_wakeup(self._manager.list_alarms(), now)
        if wake is None:
            return self._max_tick
        seconds = (wake - now).total_seconds()
        return max(0.0, min(seconds, self._max_tick))

    def _announce(self) -> None:
        now = self._clock.now()
        alarms = self._manager.list_alarms()
        armed = sum(1 for a in alarms if a.enabled)
        wake = next_wakeup(alarms, now)
        nxt = f"next ring at {wake:%a %H:%M}" if wake else "no upcoming alarms"
        self._println(f"alarmclock running - {armed} armed, {nxt}. Press Ctrl-C to stop.")

    @staticmethod
    def _name(alarm: Alarm) -> str:
        return alarm.label or "alarm"

    def _println(self, text: str) -> None:
        self._out.write(text + "\n")
        self._out.flush()
