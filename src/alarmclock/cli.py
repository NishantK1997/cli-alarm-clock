"""Command-line interface: argument parsing, handlers, and rendering.

This is the outermost layer. It translates argv into :class:`AlarmManager` calls,
renders results for humans, and maps the typed exception hierarchy onto concise
stderr messages and exit codes (tracebacks only under ``--debug``).
"""

from __future__ import annotations

import argparse
import sys
from datetime import date, datetime

from . import __version__
from .clock import SystemClock
from .config import DEFAULT_RING_TIMEOUT_SECONDS, DEFAULT_SNOOZE_MINUTES, resolve_data_file
from .exceptions import AlarmClockError, ValidationError
from .models import Alarm, describe_days, parse_days, parse_time
from .ringer import InteractiveRinger
from .runner import Runner
from .scheduler import next_occurrence
from .service import AlarmManager
from .storage import JsonStore


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 1

    manager = AlarmManager(JsonStore(resolve_data_file(args.data_file)), clock=SystemClock())
    try:
        exit_code: int = args.handler(args, manager)
        return exit_code
    except AlarmClockError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
        return 130
    except Exception:
        if args.debug:
            raise
        print(
            "error: an unexpected error occurred (run with --debug for details).", file=sys.stderr
        )
        return 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="alarmclock",
        description="A command-line alarm clock with recurring alarms, snooze, and sound.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--data-file", help="path to the alarm store (overrides env/default).")
    parser.add_argument(
        "--debug", action="store_true", help="show tracebacks on unexpected errors."
    )
    parser.set_defaults(command=None)

    sub = parser.add_subparsers(dest="command")

    p_add = sub.add_parser("add", help="add a new alarm")
    p_add.add_argument("time", help="ring time in 24h HH:MM (e.g. 07:30)")
    p_add.add_argument("-l", "--label", default="", help="a label for the alarm")
    p_add.add_argument(
        "-r",
        "--repeat",
        default="once",
        help="once | daily | weekdays | weekends | weekday list (e.g. mon,wed,fri)",
    )
    p_add.add_argument("-d", "--date", help="one-off date YYYY-MM-DD (only with --repeat once)")
    p_add.add_argument(
        "-s",
        "--snooze",
        type=int,
        default=DEFAULT_SNOOZE_MINUTES,
        help=f"snooze length in minutes (default {DEFAULT_SNOOZE_MINUTES})",
    )
    p_add.set_defaults(handler=_cmd_add)

    p_list = sub.add_parser("list", help="list all alarms")
    p_list.set_defaults(handler=_cmd_list)

    p_remove = sub.add_parser("remove", help="remove an alarm by id")
    p_remove.add_argument("id", help="alarm id (or unambiguous prefix)")
    p_remove.set_defaults(handler=_cmd_remove)

    p_enable = sub.add_parser("enable", help="enable an alarm")
    p_enable.add_argument("id", help="alarm id (or unambiguous prefix)")
    p_enable.set_defaults(handler=lambda a, m: _cmd_toggle(a, m, enabled=True))

    p_disable = sub.add_parser("disable", help="disable an alarm")
    p_disable.add_argument("id", help="alarm id (or unambiguous prefix)")
    p_disable.set_defaults(handler=lambda a, m: _cmd_toggle(a, m, enabled=False))

    p_run = sub.add_parser("run", help="run the foreground loop that rings due alarms")
    p_run.add_argument(
        "-t",
        "--timeout",
        type=int,
        default=DEFAULT_RING_TIMEOUT_SECONDS,
        help=f"seconds to ring before auto-dismiss (default {DEFAULT_RING_TIMEOUT_SECONDS})",
    )
    p_run.set_defaults(handler=_cmd_run)

    return parser


def _cmd_add(args: argparse.Namespace, manager: AlarmManager) -> int:
    at = parse_time(args.time)
    days = parse_days(args.repeat)
    on = _parse_date(args.date) if args.date else None
    alarm = manager.add(at=at, label=args.label, days=days, on=on, snooze_minutes=args.snooze)
    print(f"Added alarm {alarm.id} at {alarm.time:%H:%M} ({describe_days(alarm.days)}).")
    return 0


def _cmd_list(args: argparse.Namespace, manager: AlarmManager) -> int:
    alarms = manager.list_alarms()
    if not alarms:
        print("No alarms set. Add one with:  alarmclock add 07:30 --label 'Wake up'")
        return 0
    print(_render_table(alarms, SystemClock().now()))
    return 0


def _cmd_remove(args: argparse.Namespace, manager: AlarmManager) -> int:
    alarm = manager.remove(args.id)
    print(f"Removed alarm {alarm.id} ({alarm.label or 'no label'}).")
    return 0


def _cmd_toggle(args: argparse.Namespace, manager: AlarmManager, *, enabled: bool) -> int:
    alarm = manager.set_enabled(args.id, enabled)
    print(f"{'Enabled' if enabled else 'Disabled'} alarm {alarm.id}.")
    return 0


def _cmd_run(args: argparse.Namespace, manager: AlarmManager) -> int:
    ringer = InteractiveRinger(timeout_seconds=args.timeout)
    Runner(manager, ringer, clock=SystemClock()).run()
    return 0


def _parse_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValidationError(f"Invalid date {value!r}; expected YYYY-MM-DD.") from exc


def _render_table(alarms: list[Alarm], now: datetime) -> str:
    headers = ("ID", "TIME", "REPEAT", "LABEL", "STATUS", "NEXT RING")
    rows = [headers]
    for alarm in alarms:
        rows.append(
            (
                alarm.id,
                alarm.time.strftime("%H:%M"),
                describe_days(alarm.days),
                alarm.label or "-",
                _status(alarm),
                _format_next(next_occurrence(alarm, now), now),
            )
        )
    widths = [max(len(row[i]) for row in rows) for i in range(len(headers))]
    lines = []
    for index, row in enumerate(rows):
        lines.append("  ".join(cell.ljust(widths[i]) for i, cell in enumerate(row)))
        if index == 0:
            lines.append("  ".join("-" * widths[i] for i in range(len(headers))))
    return "\n".join(lines)


def _status(alarm: Alarm) -> str:
    if not alarm.enabled:
        return "disabled"
    if alarm.is_snoozed:
        return "snoozed"
    return "on"


def _format_next(occurrence: datetime | None, now: datetime) -> str:
    if occurrence is None:
        return "-"
    if occurrence.date() == now.date():
        return f"today {occurrence:%H:%M}"
    return occurrence.strftime("%a %d %b %H:%M")


if __name__ == "__main__":
    raise SystemExit(main())
