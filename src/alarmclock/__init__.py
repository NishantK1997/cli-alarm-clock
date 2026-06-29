"""alarmclock: a production-grade command-line alarm clock.

The package separates a pure, testable core (``models``, ``scheduler``,
``storage``, ``service``) from IO-heavy edges (``sound``, ``ringer``,
``runner``, ``cli``). See ``docs/design.md`` for the full architecture.
"""

__version__ = "0.1.0"

__all__ = ["__version__"]
