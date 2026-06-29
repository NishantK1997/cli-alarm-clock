"""Persistence: a JSON-backed alarm store with atomic writes.

The store is a single versioned JSON document. Writes go to a temporary file in
the same directory and are swapped in with :func:`os.replace`, which is atomic on
POSIX and Windows, so a crash mid-write can never corrupt an existing store.
"""

from __future__ import annotations

import json
import os
import tempfile
from datetime import date, datetime, time
from pathlib import Path
from typing import Any

from .exceptions import StorageError
from .models import Alarm

#: Bumped when the on-disk format changes; enables forward-compatible migrations.
SCHEMA_VERSION = 1

_TIME_FMT = "%H:%M"


def _time_to_str(value: time) -> str:
    return value.strftime(_TIME_FMT)


def _time_from_str(value: str) -> time:
    parsed = datetime.strptime(value, _TIME_FMT)
    return time(parsed.hour, parsed.minute)


def _dt_to_str(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def _dt_from_str(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


def alarm_to_dict(alarm: Alarm) -> dict[str, Any]:
    """Serialize an :class:`Alarm` to a JSON-compatible dict."""
    return {
        "id": alarm.id,
        "time": _time_to_str(alarm.time),
        "label": alarm.label,
        "days": sorted(alarm.days),
        "date": alarm.date.isoformat() if alarm.date is not None else None,
        "enabled": alarm.enabled,
        "snooze_minutes": alarm.snooze_minutes,
        "created_at": alarm.created_at.isoformat(),
        "snoozed_until": _dt_to_str(alarm.snoozed_until),
        "last_triggered": _dt_to_str(alarm.last_triggered),
    }


def alarm_from_dict(data: dict[str, Any]) -> Alarm:
    """Deserialize a dict (as produced by :func:`alarm_to_dict`) into an Alarm."""
    try:
        return Alarm(
            id=data["id"],
            time=_time_from_str(data["time"]),
            label=data.get("label", ""),
            days=frozenset(data.get("days", [])),
            date=date.fromisoformat(data["date"]) if data.get("date") else None,
            enabled=data.get("enabled", True),
            snooze_minutes=data.get("snooze_minutes", 9),
            created_at=_dt_from_str(data.get("created_at")) or datetime.now(),
            snoozed_until=_dt_from_str(data.get("snoozed_until")),
            last_triggered=_dt_from_str(data.get("last_triggered")),
        )
    except (KeyError, ValueError) as exc:
        raise StorageError(f"Malformed alarm record: {exc}") from exc


class JsonStore:
    """Reads and writes the alarm list at a fixed path."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> list[Alarm]:
        """Return all stored alarms, or an empty list if the store is absent."""
        if not self.path.exists():
            return []
        try:
            raw = self.path.read_text(encoding="utf-8")
            document = json.loads(raw)
        except (OSError, json.JSONDecodeError) as exc:
            raise StorageError(f"Could not read alarm store at {self.path}: {exc}") from exc
        records = document.get("alarms", []) if isinstance(document, dict) else []
        return [alarm_from_dict(record) for record in records]

    def save(self, alarms: list[Alarm]) -> None:
        """Persist ``alarms`` atomically, creating the parent directory if needed."""
        document = {
            "version": SCHEMA_VERSION,
            "alarms": [alarm_to_dict(alarm) for alarm in alarms],
        }
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self._atomic_write(json.dumps(document, indent=2, sort_keys=True))
        except OSError as exc:
            raise StorageError(f"Could not write alarm store at {self.path}: {exc}") from exc

    def _atomic_write(self, text: str) -> None:
        fd, tmp_name = tempfile.mkstemp(dir=self.path.parent, prefix=".alarms-", suffix=".tmp")
        tmp_path = Path(tmp_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(text)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp_path, self.path)
        except BaseException:
            tmp_path.unlink(missing_ok=True)
            raise
