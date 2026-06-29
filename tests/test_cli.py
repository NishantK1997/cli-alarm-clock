from pathlib import Path

import pytest

from alarmclock.cli import main
from alarmclock.storage import JsonStore


@pytest.fixture
def data_file(tmp_path: Path) -> Path:
    return tmp_path / "alarms.json"


def run(data_file: Path, *args: str) -> int:
    return main(["--data-file", str(data_file), *args])


class TestAdd:
    def test_add_persists(self, data_file: Path, capsys: pytest.CaptureFixture[str]) -> None:
        assert run(data_file, "add", "07:30", "--label", "Wake", "--repeat", "weekdays") == 0
        out = capsys.readouterr().out
        assert "Added alarm" in out and "Weekdays" in out

        stored = JsonStore(data_file).load()
        assert len(stored) == 1
        assert stored[0].label == "Wake"

    def test_add_invalid_time_errors(
        self, data_file: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run(data_file, "add", "7pm") == 1
        assert "error" in capsys.readouterr().err.lower()

    def test_add_date_with_recurrence_errors(self, data_file: Path) -> None:
        assert run(data_file, "add", "07:30", "--repeat", "daily", "--date", "2030-06-01") == 1

    def test_add_invalid_date_errors(self, data_file: Path) -> None:
        assert run(data_file, "add", "07:30", "--date", "31-06-2030") == 1


class TestListRemoveToggle:
    def test_list_empty(self, data_file: Path, capsys: pytest.CaptureFixture[str]) -> None:
        assert run(data_file, "list") == 0
        assert "No alarms set" in capsys.readouterr().out

    def test_list_shows_added(self, data_file: Path, capsys: pytest.CaptureFixture[str]) -> None:
        run(data_file, "add", "07:30", "--label", "Standup", "--repeat", "weekdays")
        capsys.readouterr()
        assert run(data_file, "list") == 0
        out = capsys.readouterr().out
        assert "Standup" in out and "07:30" in out and "Weekdays" in out

    def test_remove(self, data_file: Path, capsys: pytest.CaptureFixture[str]) -> None:
        run(data_file, "add", "07:30")
        alarm_id = JsonStore(data_file).load()[0].id
        capsys.readouterr()
        assert run(data_file, "remove", alarm_id) == 0
        assert JsonStore(data_file).load() == []

    def test_remove_unknown_errors(self, data_file: Path) -> None:
        assert run(data_file, "remove", "nope") == 1

    def test_disable_then_enable(self, data_file: Path) -> None:
        run(data_file, "add", "07:30")
        alarm_id = JsonStore(data_file).load()[0].id
        assert run(data_file, "disable", alarm_id) == 0
        assert JsonStore(data_file).load()[0].enabled is False
        assert run(data_file, "enable", alarm_id) == 0
        assert JsonStore(data_file).load()[0].enabled is True


class TestTopLevel:
    def test_no_command_prints_help(self, data_file: Path) -> None:
        assert main(["--data-file", str(data_file)]) == 1

    def test_version_exits_zero(self) -> None:
        with pytest.raises(SystemExit) as exc:
            main(["--version"])
        assert exc.value.code == 0
