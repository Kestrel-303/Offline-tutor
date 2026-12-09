"""Tests for the per-skill progress counters. Skill names are made up."""

import sqlite3
from pathlib import Path

import pytest

from offline_tutor.progress import (
    SkillProgress,
    get_progress,
    record_attempt,
    reset_progress,
    weak_topic,
)

# Non-ASCII test characters, built with chr() so the formatter keeps the
# source ASCII-only.
E_ACUTE = chr(0x00E9)
ETHIOPIC_HA = chr(0x1200)


@pytest.fixture
def db(tmp_path: Path) -> Path:
    return tmp_path / "progress.db"


def _record(db: Path, skill: str, results: list[bool]) -> None:
    for r in results:
        record_attempt(db, skill, r)


def test_empty_db_has_no_progress(db: Path) -> None:
    assert get_progress(db) == ()
    assert weak_topic(db) is None


def test_counters_add_up(db: Path) -> None:
    _record(db, "blorb", [True, False, True, True])
    assert get_progress(db) == (SkillProgress("blorb", 4, 3, 0.75),)


def test_accuracy(db: Path) -> None:
    _record(db, "all-right", [True, True])
    _record(db, "all-wrong", [False, False, False])
    _record(db, "third", [True, False, False])
    by_skill = {p.skill: p for p in get_progress(db)}
    assert by_skill["all-right"].accuracy == 1.0
    assert by_skill["all-wrong"].accuracy == 0.0
    assert by_skill["third"].accuracy == pytest.approx(1 / 3)


def test_zero_attempts_accuracy_is_zero(db: Path) -> None:
    assert get_progress(db, ["nothing-yet"]) == (
        SkillProgress("nothing-yet", 0, 0, 0.0),
    )


def test_all_skills_sorted_by_name(db: Path) -> None:
    for skill in ["zorp", "Blorb", "alpha", "blorb"]:
        record_attempt(db, skill, True)
    assert [p.skill for p in get_progress(db)] == ["Blorb", "alpha", "blorb", "zorp"]


def test_requested_skills_keep_order_and_include_missing(db: Path) -> None:
    _record(db, "blorb", [True, False])
    result = get_progress(db, ["zorp", "blorb", "zorp"])
    assert result == (
        SkillProgress("zorp", 0, 0, 0.0),
        SkillProgress("blorb", 2, 1, 0.5),
    )


def test_requested_missing_skill_is_not_stored(db: Path) -> None:
    get_progress(db, ["zorp"])
    assert get_progress(db) == ()


def test_weak_topic_respects_threshold(db: Path) -> None:
    _record(db, "few", [False, False])  # 0% but only 2 attempts
    _record(db, "many", [True, True, False])  # 67%, 3 attempts
    assert weak_topic(db) == "many"
    assert weak_topic(db, min_attempts=2) == "few"
    assert weak_topic(db, min_attempts=4) is None


def test_weak_topic_lowest_accuracy_wins(db: Path) -> None:
    _record(db, "good", [True, True, True])
    _record(db, "bad", [True, False, False])
    _record(db, "middle", [True, True, False])
    assert weak_topic(db) == "bad"


def test_weak_topic_tie_broken_by_name(db: Path) -> None:
    # 1/3 and 2/6 are the same accuracy.
    _record(db, "zorp", [True, False, False])
    _record(db, "blorb", [True, True, False, False, False, False])
    assert weak_topic(db) == "blorb"


def test_reset_clears_everything(db: Path) -> None:
    _record(db, "blorb", [True, False, True])
    reset_progress(db)
    assert get_progress(db) == ()
    assert weak_topic(db) is None
    record_attempt(db, "blorb", False)
    assert get_progress(db) == (SkillProgress("blorb", 1, 0, 0.0),)


def test_reset_on_new_db_is_fine(db: Path) -> None:
    reset_progress(db)
    assert get_progress(db) == ()


def test_persists_across_calls_and_str_path(db: Path) -> None:
    record_attempt(db, "blorb", True)
    record_attempt(str(db), "blorb", False)
    assert get_progress(str(db)) == (SkillProgress("blorb", 2, 1, 0.5),)
    assert db.exists()


def test_connection_closed_after_each_call(db: Path) -> None:
    record_attempt(db, "blorb", True)
    # On Windows an open connection would lock the file and block this.
    db.unlink()
    assert not db.exists()


@pytest.mark.parametrize(
    "skill",
    [
        "x'); DROP TABLE skill_progress; --",
        "quote \" and ' mix",
        "100% under_score",
        "  padded  ",
        "line\nbreak",
        "caf" + E_ACUTE + " " + ETHIOPIC_HA,
    ],
)
def test_odd_skill_strings_stored_safely(db: Path, skill: str) -> None:
    record_attempt(db, "other", True)
    _record(db, skill, [True, False, False])
    assert get_progress(db, [skill]) == (SkillProgress(skill, 3, 1, 1 / 3),)
    assert {p.skill for p in get_progress(db)} == {"other", skill}
    assert weak_topic(db) == skill


def test_only_counters_are_stored(db: Path) -> None:
    record_attempt(db, "blorb", True)
    with sqlite3.connect(db) as conn:
        tables = conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        ).fetchall()
        columns = [row[1] for row in conn.execute("PRAGMA table_info(skill_progress)")]
    conn.close()
    assert tables == [("skill_progress",)]
    assert columns == ["skill", "attempts", "correct"]


def test_rejects_non_bool_correct(db: Path) -> None:
    with pytest.raises(TypeError):
        record_attempt(db, "blorb", 1)  # type: ignore[arg-type]


def test_rejects_empty_skill(db: Path) -> None:
    with pytest.raises(ValueError):
        record_attempt(db, "", True)
