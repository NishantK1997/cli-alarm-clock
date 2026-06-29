"""Configuration and path resolution.

Centralizes defaults and the rules for locating the data file so the rest of
the code never hard-codes paths. Resolution order for the data file:

1. an explicit path passed on the CLI (``--data-file``),
2. the ``ALARMCLOCK_DATA_FILE`` environment variable,
3. ``$XDG_CONFIG_HOME/alarmclock/alarms.json`` (or ``~/.config/...``).
"""

from __future__ import annotations

import os
from pathlib import Path

APP_NAME = "alarmclock"
DATA_FILE_NAME = "alarms.json"
DATA_FILE_ENV = "ALARMCLOCK_DATA_FILE"

#: Optional path to a custom sound file (wav/mp3) played when an alarm rings.
SOUND_FILE_ENV = "ALARMCLOCK_SOUND_FILE"

#: Default snooze length, in minutes, when none is specified for an alarm.
DEFAULT_SNOOZE_MINUTES = 9

#: How long (seconds) a ring waits for a snooze/dismiss before auto-dismissing.
DEFAULT_RING_TIMEOUT_SECONDS = 60

#: Upper bound (seconds) on a single run-loop sleep, so newly added alarms and
#: clock drift are picked up promptly even when the next alarm is far away.
MAX_TICK_SECONDS = 5.0

#: How long after its scheduled instant an alarm may still fire. Bounds how late
#: a busy/slept loop may ring while preventing long-past alarms from resurrecting.
DUE_GRACE_SECONDS = 120


def default_config_dir() -> Path:
    """Return the XDG-compliant config directory for the app."""
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else Path.home() / ".config"
    return base / APP_NAME


def resolve_data_file(explicit: str | os.PathLike[str] | None = None) -> Path:
    """Resolve the alarm store path using the documented precedence."""
    if explicit is not None:
        return Path(explicit).expanduser()
    env = os.environ.get(DATA_FILE_ENV)
    if env:
        return Path(env).expanduser()
    return default_config_dir() / DATA_FILE_NAME
