"""Per-skill practice counters stored in SQLite.

Standard-library sqlite3 only. One row per skill in table skill_progress,
holding two counters: attempts and correct. Nothing else is stored: no
answer text, no timestamps, no student names (one student per device).

A skill is a plain string chosen by the caller. Every call opens its own
connection, creates the table if it is missing, and closes the connection
before returning. The parent folder of db_path must already exist.
"""

import sqlite3
from collections.abc import Iterable
from contextlib import closing
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

_SCHEMA = """
CREATE TABLE IF NOT EXISTS skill_progress (
    skill TEXT PRIMARY KEY,
    attempts INTEGER NOT NULL CHECK (attempts >= 0),
    correct INTEGER NOT NULL CHECK (correct >= 0 AND correct <= attempts)
);
"""


@dataclass(frozen=True)
class SkillProgress:
    skill: str
    attempts: int
    correct: int
    accuracy: float  # correct / attempts, 0.0 when attempts is 0


def _progress(skill: str, attempts: int, correct: int) -> SkillProgress:
    accuracy = correct / attempts if attempts else 0.0
    return SkillProgress(skill, attempts, correct, accuracy)


def _connect(db_path: str | Path) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.executescript(_SCHEMA)
    return conn


def _rows(db_path: str | Path) -> list[tuple[str, int, int]]:
    with closing(_connect(db_path)) as conn:
        return conn.execute(
            "SELECT skill, attempts, correct FROM skill_progress ORDER BY skill"
        ).fetchall()


def record_attempt(db_path: str | Path, skill: str, correct: bool) -> None:
    """Add one attempt for skill, and one correct answer if correct is True."""
    if not isinstance(correct, bool):
        raise TypeError("correct must be a bool")
    if not skill:
        raise ValueError("skill must be a non-empty string")
    with closing(_connect(db_path)) as conn, conn:
        conn.execute(
            "INSERT INTO skill_progress (skill, attempts, correct) VALUES (?, 1, ?)"
            " ON CONFLICT (skill) DO UPDATE SET"
            " attempts = attempts + 1, correct = correct + excluded.correct",
            (skill, int(correct)),
        )


def get_progress(
    db_path: str | Path, skills: Iterable[str] = ()
) -> tuple[SkillProgress, ...]:
    """Return progress per skill.

    With skills given: one entry per requested skill, in the order given
    (repeats dropped), with zeros for skills that have no row. With no
    skills: every stored skill, sorted by skill name.
    """
    stored = {skill: (attempts, correct) for skill, attempts, correct in _rows(db_path)}
    requested = list(dict.fromkeys(skills))
    if not requested:
        requested = sorted(stored)
    return tuple(_progress(s, *stored.get(s, (0, 0))) for s in requested)


def weak_topic(db_path: str | Path, min_attempts: int = 3) -> str | None:
    """Return the skill with the lowest accuracy, or None.

    Only skills with at least min_attempts attempts count. Accuracy is
    compared exactly (as fractions); ties go to the first skill name.
    """
    candidates = [
        (Fraction(correct, attempts), skill)
        for skill, attempts, correct in _rows(db_path)
        if attempts >= min_attempts and attempts > 0
    ]
    if not candidates:
        return None
    return min(candidates)[1]


def reset_progress(db_path: str | Path) -> None:
    """Delete all stored counters. The table itself is kept."""
    with closing(_connect(db_path)) as conn, conn:
        conn.execute("DELETE FROM skill_progress")
