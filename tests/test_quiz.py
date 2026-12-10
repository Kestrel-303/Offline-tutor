"""Tests for the quiz generator. No files, no model."""

import ast
import random
import re
from functools import cache
from pathlib import Path

import pytest
import sympy as sp

from offline_tutor import quiz
from offline_tutor.equations import Solution, classify, solve_linear
from offline_tutor.grader import to_rational
from offline_tutor.quiz import (
    QuizQuestion,
    QuizVerificationError,
    SkillId,
    check_quiz_answer,
    format_equation,
    generate_quiz,
    hint,
    worked_solution,
)

ROOT = Path(__file__).resolve().parent.parent
SEEDS = range(200)
SKILL_OPTIONS: tuple[SkillId | None, ...] = (None, "3.1.one_side", "3.1.both_sides")

_ONE_SIDE = re.compile(r"(\d)x ([+-]) (\d+) = (-?\d+)")
_BOTH_SIDES = re.compile(r"(\d)x(?: ([+-]) (\d+))? = (\d)x(?: ([+-]) (\d+))?")


@cache
def _quiz(seed: int, count: int, skill: SkillId | None) -> tuple[QuizQuestion, ...]:
    return generate_quiz(seed, count, skill)


def _all_questions() -> list[QuizQuestion]:
    return [
        q
        for seed in SEEDS
        for skill in ("3.1.one_side", "3.1.both_sides")
        for q in _quiz(seed, 5, skill)
    ]


def _answer(q: QuizQuestion) -> int:
    answer = q.expected.answer
    assert answer is not None and answer.q == 1
    return int(answer.p)


def _signed(sign: str | None, digits: str | None) -> int:
    if digits is None:
        return 0
    return -int(digits) if sign == "-" else int(digits)


# --- 1. Determinism -----------------------------------------------------------


@pytest.mark.parametrize("skill", SKILL_OPTIONS)
def test_same_seed_same_quiz(skill: SkillId | None) -> None:
    assert generate_quiz(42, 5, skill) == generate_quiz(42, 5, skill)
    assert generate_quiz(42, 5, skill) != generate_quiz(43, 5, skill)


@pytest.mark.parametrize("skill", SKILL_OPTIONS)
def test_short_quiz_is_prefix_of_long_quiz(skill: SkillId | None) -> None:
    for seed in range(20):
        assert generate_quiz(seed, 5, skill) == generate_quiz(seed, 10, skill)[:5]


def test_ids_and_prompts() -> None:
    questions = generate_quiz(7, 3)
    assert [q.id for q in questions] == ["7-0", "7-1", "7-2"]
    for q in questions:
        assert q.prompt == f"Solve for x: {q.equation}"


def test_no_duplicate_equations() -> None:
    for seed in range(50):
        for skill in SKILL_OPTIONS:
            equations = [q.equation for q in generate_quiz(seed, 20, skill)]
            assert len(set(equations)) == len(equations)


def test_mixed_quiz_uses_both_skills() -> None:
    skills = {q.skill for seed in range(10) for q in generate_quiz(seed, 10)}
    assert skills == {"3.1.one_side", "3.1.both_sides"}


# --- 2 and 3. Answers, ranges, classification ----------------------------------


def test_answers_match_solver_and_ranges() -> None:
    for q in _all_questions():
        x0 = _answer(q)
        assert -10 <= x0 <= 10
        solution = solve_linear(q.equation)
        assert solution.outcome == "unique"
        assert solution.answer == sp.Integer(x0)
        assert q.solution == solution
        assert q.expected.variable == "x" and q.expected.outcome == "unique"
        if q.skill == "3.1.one_side":
            m = _ONE_SIDE.fullmatch(q.equation)
            assert m, q.equation
            a, b, c = int(m[1]), _signed(m[2], m[3]), int(m[4])
            assert 2 <= a <= 9
            assert -20 <= b <= 20 and b != 0
            assert c == a * x0 + b
        else:
            m = _BOTH_SIDES.fullmatch(q.equation)
            assert m, q.equation
            a, b = int(m[1]), _signed(m[2], m[3])
            c, d = int(m[4]), _signed(m[5], m[6])
            assert 2 <= a <= 9 and 2 <= c <= 9 and c != a
            assert -20 <= b <= 20
            assert d == (a - c) * x0 + b


def test_classify_linear_one_var() -> None:
    for q in _all_questions():
        assert classify(q.equation) == "linear_one_var", q.equation


# --- 4. Formatter ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("args", "text", "x0"),
    [
        ((3, 5, 0, 20), "3x + 5 = 20", "5"),
        ((3, -5, 0, 10), "3x - 5 = 10", "5"),
        ((5, 3, 2, -7), "5x + 3 = 2x - 7", "-10/3"),
        ((5, 0, 2, 12), "5x = 2x + 12", "4"),  # b = 0
        ((5, 3, 2, 0), "5x + 3 = 2x", "-1"),  # d = 0
        ((3, 6, 0, 0), "3x + 6 = 0", "-2"),  # c = 0 in one_side
        ((4, -8, 0, -20), "4x - 8 = -20", "-3"),  # negative b, negative constant
        ((6, -2, 3, -11), "6x - 2 = 3x - 11", "-3"),  # negative b and d
        ((7, -9, 0, -9), "7x - 9 = -9", "0"),  # x0 = 0
        ((5, 0, 2, 0), "5x = 2x", "0"),  # b = d = 0, x0 = 0
    ],
)
def test_format_equation(args: tuple[int, int, int, int], text: str, x0: str) -> None:
    assert format_equation(*args) == text
    assert " + -" not in text and "+ 0" not in text and "- 0" not in text
    solution = solve_linear(text)
    assert solution.outcome == "unique"
    assert solution.answer == to_rational(x0)


def test_format_equation_negative_x0_from_template() -> None:
    a, b, c, x0 = 4, 7, 2, -6
    text = format_equation(a, b, c, (a - c) * x0 + b)
    assert text == "4x + 7 = 2x - 5"
    assert solve_linear(text).answer == sp.Integer(x0)


# --- 5. Grading -----------------------------------------------------------------


def _question_with_answer(value: int) -> QuizQuestion:
    for seed in range(1000):
        for q in generate_quiz(seed, 20):
            if _answer(q) == value:
                return q
    raise AssertionError(f"no question with answer {value}")


@pytest.mark.parametrize("text", ["x = 4", "4 = x", "8/2", "x=4", "x = 4.0"])
def test_equivalent_answers_correct(text: str) -> None:
    result = check_quiz_answer(_question_with_answer(4), text)
    assert result.correct
    assert result.grade.verdict == "correct" and result.grade.code == "ok"


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("x = 5", "wrong_value"),
        ("-4", "wrong_value"),
        ("4.001", "rounded"),
        ("y = 4", "wrong_variable"),
        ("", "empty"),
        ("four", "not_a_number"),
    ],
)
def test_wrong_answers_rejected(text: str, code: str) -> None:
    q = _question_with_answer(4)
    result = check_quiz_answer(q, text)
    assert not result.correct
    assert result.grade.verdict != "correct"
    assert result.grade.code == code
    assert result.question_id == q.id and result.skill == q.skill


# --- 6. Hints -------------------------------------------------------------------


def _shows_answer(text: str, x0: int) -> bool:
    """True if text contains "x = x0" as an equation, allowing for spacing."""
    pattern = rf"(?<![\w)/.-])x\s*=\s*{re.escape(str(x0))}(?![\d/])"
    return re.search(pattern, text) is not None


def test_shows_answer_helper() -> None:
    assert _shows_answer("...: x = 5.", 5)
    assert _shows_answer("x=5", 5)
    assert _shows_answer("x = -5.", -5)
    assert not _shows_answer("...: 3x = 15.", 5)
    assert not _shows_answer("...: 3x = 15.", 15)
    assert not _shows_answer("x = 50", 5)
    assert not _shows_answer("x = -5", 5)
    assert not _shows_answer("-x = 5", 5)


def test_hint_never_shows_answer() -> None:
    for q in _all_questions():
        x0 = _answer(q)
        text = hint(q)
        assert text == q.solution.steps[0]
        assert not _shows_answer(text, x0), (q.equation, text)
        assert not text.startswith("Answer:")
        assert text != worked_solution(q)[-2]  # the "Answer:" line


def test_worked_solution_is_all_steps() -> None:
    q = generate_quiz(3, 1)[0]
    assert worked_solution(q) == q.solution.steps
    assert any(s.startswith("Answer:") for s in worked_solution(q))


def test_leaking_hint_is_redrawn(monkeypatch: pytest.MonkeyPatch) -> None:
    # "5x = 4x + 3" is valid, but its first step ends "x = 3".
    assert _shows_answer(solve_linear("5x = 4x + 3").steps[0], 3)
    draws = iter([("5x = 4x + 3", 3), ("3x + 5 = 20", 5)])
    monkeypatch.setattr(quiz, "_draw", lambda rng, skill: next(draws))
    (q,) = generate_quiz(1, 1, "3.1.both_sides")
    assert q.equation == "3x + 5 = 20"


# --- 7. Arguments and immutability ----------------------------------------------


@pytest.mark.parametrize("count", [0, 21, -1])
def test_bad_count(count: int) -> None:
    with pytest.raises(ValueError):
        generate_quiz(1, count)


def test_unknown_skill() -> None:
    with pytest.raises(ValueError):
        generate_quiz(1, 5, "3.2.quadratics")  # type: ignore[arg-type]


def test_count_limits_allowed() -> None:
    assert len(generate_quiz(1, 1)) == 1
    assert len(generate_quiz(1, 20)) == 20


def test_dataclasses_are_frozen() -> None:
    q = generate_quiz(1, 1)[0]
    result = check_quiz_answer(q, "1")
    with pytest.raises(AttributeError):
        q.equation = "x = 1"  # type: ignore[misc]
    with pytest.raises(AttributeError):
        result.correct = True  # type: ignore[misc]


# --- 8. Global random state -----------------------------------------------------


def test_global_random_state_untouched() -> None:
    random.seed(123)
    before = random.getstate()
    generate_quiz(5, 10)
    assert random.getstate() == before


def test_global_seed_ignored() -> None:
    random.seed(1)
    first = generate_quiz(5, 10)
    random.seed(2)
    second = generate_quiz(5, 10)
    assert first == second


# --- 9. Source rules ------------------------------------------------------------


def test_quiz_imports() -> None:
    source = (ROOT / "src" / "offline_tutor" / "quiz.py").read_text("utf-8")
    modules: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.module is not None and node.level == 0
            modules.add(node.module)
    assert not any("router" in m or "eval" in m for m in modules)
    assert modules <= {
        "random",
        "dataclasses",
        "typing",
        "sympy",
        "offline_tutor.equations",
        "offline_tutor.grader",
    }
    assert source.isascii()


# --- 10. Verification failures --------------------------------------------------


def test_wrong_solver_answer_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    def wrong(text: str) -> Solution:
        real = solve_linear(text)
        return Solution(
            real.variable, real.interpreted, real.steps, "unique", sp.Integer(99)
        )

    monkeypatch.setattr(quiz, "solve_linear", wrong)
    with pytest.raises(QuizVerificationError):
        generate_quiz(1, 1)


def test_wrong_classification_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(quiz, "classify", lambda text: "linear_other")
    with pytest.raises(QuizVerificationError):
        generate_quiz(1, 1)


def test_no_distinct_question_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(quiz, "_draw", lambda rng, skill: ("3x + 5 = 20", 5))
    with pytest.raises(QuizVerificationError):
        generate_quiz(1, 2)
