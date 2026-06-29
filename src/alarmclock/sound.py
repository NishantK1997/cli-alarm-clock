"""Best-effort, cross-platform audible alert.

Strategy, in order of preference:

1. If a sound file is configured (``ALARMCLOCK_SOUND_FILE``) and a native player
   exists, play it.
2. On Windows, emit a tone via ``winsound.Beep``.
3. Otherwise, write the ASCII bell (``\\a``) to the terminal.

Sound is a non-essential side effect: every path is wrapped so a failure
degrades to silence (and the on-screen message) rather than crashing the alarm.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from .config import SOUND_FILE_ENV

# Linux/macOS CLI players, tried in order; first found wins.
_PLAYER_CANDIDATES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("paplay", ()),
    ("aplay", ("-q",)),
    ("ffplay", ("-nodisp", "-autoexit", "-loglevel", "quiet")),
    ("afplay", ()),
)


def _configured_sound_file() -> Path | None:
    value = os.environ.get(SOUND_FILE_ENV)
    if not value:
        return None
    path = Path(value).expanduser()
    return path if path.is_file() else None


def _find_player() -> tuple[str, tuple[str, ...]] | None:
    for name, args in _PLAYER_CANDIDATES:
        if shutil.which(name):
            return name, args
    return None


def _play_file(path: Path) -> bool:
    player = _find_player()
    if player is None:
        return False
    name, args = player
    try:
        subprocess.run(
            [name, *args, str(path)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return True


def _winsound_beep() -> bool:
    if sys.platform != "win32":
        return False
    try:
        import winsound

        winsound.Beep(880, 600)
    except Exception:
        return False
    return True


def _terminal_bell() -> None:
    try:
        sys.stdout.write("\a")
        sys.stdout.flush()
    except Exception:
        pass


def ring() -> None:
    """Emit a single audible alert. Never raises."""
    sound_file = _configured_sound_file()
    if sound_file is not None and _play_file(sound_file):
        return
    if _winsound_beep():
        return
    _terminal_bell()
