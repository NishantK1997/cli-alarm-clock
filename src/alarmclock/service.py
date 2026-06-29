"""Application service: orchestrates alarm operations over the store.

:class:`AlarmManager` is the single entry point the CLI and runner use. It owns id
generation, one-off date resolution, and the load/modify/save cycle, so callers
never touch persistence or domain invariants directly. Each mutating call reloads
the store, applies its change, and saves -- keeping concurrent invocations (e.g. a
running ``run`` loop plus an ``add`` from another shell) consistent.
"""

from __future__ import annotations

import secrets
from collections.abc import Callable
from dataclasses import replace
from datetime import date, datetime, time

from .clock import Clock, SystemClock
from .config import DEFAULT_SNOOZE_MINUTES
from .exceptions import AlarmNotFoundError, ValidationError
from .models import Alarm
from .scheduler import next_occurrence
from .storage import JsonStore

_ID_BYTES = 3  # 6 hex chars: ample for human-scale alarm counts


class AlarmManager:
    def __init__(self, store: JsonStore, clock: Clock | None = None) -> None:
        self._store = store
        self._clock = clock or SystemClock()

    def list_alarms(self) -> list[Alarm]:
        """Return all alarms, ordered by time of day then label."""
        alarms = self._store.load()
        alarms.sort(key=lambda a: (a.time, a.label))
        return alarms

    def get(self, id_or_prefix: str) -> Alarm:
        """Resolve an alarm by exact id or unambiguous id prefix."""
        return self._resolve(self._store.load(), id_or_prefix)

    def add(
        self,
        *,
        at: time,
        label: str = "",
        days: frozenset[int] = frozenset(),
        on: date | None = None,
        snooze_minutes: int = DEFAULT_SNOOZE_MINUTES,
    ) -> Alarm:
        """Create and persist a new alarm, returning it.

        One-off alarms with no explicit date are pinned to their next concrete
        occurrence (today or tomorrow) so later scheduling is unambiguous.
        """
        alarms = self._store.load()
        now = self._clock.now()
        alarm = Alarm(
            id=self._unique_id(alarms),
            time=at,
            label=label,
            days=days,
            date=on,
            snooze_minutes=snooze_minutes,
            created_at=now,
        )
        if alarm.is_one_off and alarm.date is None:
            occurrence = next_occurrence(alarm, now)
            if occurrence is not None:
                alarm = replace(alarm, date=occurrence.date())
        alarms.append(alarm)
        self._store.save(alarms)
        return alarm

    def remove(self, id_or_prefix: str) -> Alarm:
        """Delete an alarm, returning the removed record."""
        alarms = self._store.load()
        target = self._resolve(alarms, id_or_prefix)
        self._store.save([a for a in alarms if a.id != target.id])
        return target

    def set_enabled(self, id_or_prefix: str, enabled: bool) -> Alarm:
        """Enable or disable an alarm without deleting it."""
        return self._mutate(id_or_prefix, lambda a: replace(a, enabled=enabled))

    def snooze(self, alarm_id: str, until: datetime) -> Alarm:
        """Re-arm an alarm to ring again at ``until``."""
        return self._mutate(alarm_id, lambda a: a.with_snooze(until))

    def dismiss(self, alarm_id: str, fired_at: datetime) -> Alarm:
        """Clear snooze and record the firing (disabling one-off alarms)."""
        return self._mutate(alarm_id, lambda a: a.cleared(last_triggered=fired_at))

    def _mutate(self, id_or_prefix: str, change: Callable[[Alarm], Alarm]) -> Alarm:
        alarms = self._store.load()
        target = self._resolve(alarms, id_or_prefix)
        updated = change(target)
        self._store.save([updated if a.id == target.id else a for a in alarms])
        return updated

    def _resolve(self, alarms: list[Alarm], id_or_prefix: str) -> Alarm:
        matches = [a for a in alarms if a.id == id_or_prefix]
        if not matches:
            matches = [a for a in alarms if a.id.startswith(id_or_prefix)]
        if not matches:
            raise AlarmNotFoundError(id_or_prefix)
        if len(matches) > 1:
            raise ValidationError(f"Ambiguous id {id_or_prefix!r}; matches {len(matches)} alarms.")
        return matches[0]

    def _unique_id(self, alarms: list[Alarm]) -> str:
        existing = {a.id for a in alarms}
        while True:
            candidate = secrets.token_hex(_ID_BYTES)
            if candidate not in existing:
                return candidate
