"""The ring interaction: make noise and read the user's snooze/dismiss choice.

The *decision* logic (:func:`decision_from_key`) is pure and unit-tested. The
:class:`InteractiveRinger` wraps it with terminal IO: it pulses the sound while
waiting for a keypress, and auto-dismisses when the ring times out. IO-free
callers (tests, the runner under test) can substitute any object satisfying the
:class:`Ringer` protocol.
"""

from __future__ import annotations

import select
import sys
import time
from enum import Enum
from typing import Protocol, TextIO

from . import sound
from .config import DEFAULT_RING_TIMEOUT_SECONDS
from .models import Alarm

_PULSE_SECONDS = 2.0


class RingChoice(Enum):
    SNOOZE = "snooze"
    DISMISS = "dismiss"


def decision_from_key(key: str) -> RingChoice | None:
    """Map a typed line to a choice, or None if unrecognized.

    Empty input (a bare Enter) and ``d`` dismiss; ``s`` snoozes.
    """
    token = key.strip().lower()
    if token in ("s", "snooze"):
        return RingChoice.SNOOZE
    if token in ("", "d", "dismiss"):
        return RingChoice.DISMISS
    return None


class Ringer(Protocol):
    def ring(self, alarm: Alarm) -> RingChoice:
        """Alert for ``alarm`` and return the user's (or default) choice."""
        ...


class InteractiveRinger:
    """Pulses sound and reads a keypress from a TTY, with an auto-dismiss timeout."""

    def __init__(
        self,
        timeout_seconds: int = DEFAULT_RING_TIMEOUT_SECONDS,
        *,
        out: TextIO | None = None,
        in_: TextIO | None = None,
    ) -> None:
        self._timeout = timeout_seconds
        self._out = out if out is not None else sys.stdout
        self._in = in_ if in_ is not None else sys.stdin

    def ring(self, alarm: Alarm) -> RingChoice:
        self._banner(alarm)
        interactive = self._in.isatty()
        deadline = time.monotonic() + self._timeout
        while True:
            sound.ring()
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                self._println("\nRing timed out - dismissing.")
                return RingChoice.DISMISS
            wait = min(_PULSE_SECONDS, remaining)
            if not interactive:
                time.sleep(wait)
                continue
            line = self._read_line(wait)
            if line is None:
                continue
            choice = decision_from_key(line)
            if choice is not None:
                return choice
            self._println("Unrecognized input. Press [s] snooze, [d] dismiss.")

    def _read_line(self, timeout: float) -> str | None:
        try:
            ready, _, _ = select.select([self._in], [], [], timeout)
        except (OSError, ValueError):
            time.sleep(timeout)
            return None
        if not ready:
            return None
        return self._in.readline()

    def _banner(self, alarm: Alarm) -> None:
        label = alarm.label or "Alarm"
        self._println(f"\n  *** {label} - {alarm.time.strftime('%H:%M')} ***")
        self._println("  [s] snooze   [d] dismiss")

    def _println(self, text: str) -> None:
        self._out.write(text + "\n")
        self._out.flush()
