import pytest

from alarmclock import sound
from alarmclock.ringer import RingChoice, decision_from_key


@pytest.mark.parametrize(
    ("key", "expected"),
    [
        ("s", RingChoice.SNOOZE),
        ("snooze", RingChoice.SNOOZE),
        ("S", RingChoice.SNOOZE),
        ("  snooze  ", RingChoice.SNOOZE),
        ("d", RingChoice.DISMISS),
        ("dismiss", RingChoice.DISMISS),
        ("", RingChoice.DISMISS),
        ("\n", RingChoice.DISMISS),
    ],
)
def test_decision_from_key_recognized(key: str, expected: RingChoice) -> None:
    assert decision_from_key(key) == expected


@pytest.mark.parametrize("key", ["x", "yes", "12", "snz"])
def test_decision_from_key_unrecognized(key: str) -> None:
    assert decision_from_key(key) is None


def test_sound_ring_never_raises() -> None:
    # Best-effort audio must degrade silently, never propagate.
    sound.ring()
