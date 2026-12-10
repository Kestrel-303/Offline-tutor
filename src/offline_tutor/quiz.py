"""Quiz generator: template questions with SymPy-verified answers.

No language model is involved. Each question is built from a template by
picking the integer answer x0 first, then the coefficients, then computing
the constant so that x0 is the solution. Every question is then checked by
the equation engine and the grader before it is returned; any mismatch is a
bug and raises QuizVerificationError instead of being skipped.

Determinism: all draws come from one local random.Random(seed), in order, so
the same seed and arguments always give the same quiz, and a short quiz is a
prefix of a longer quiz with the same seed. The global random state is never
used or changed.
"""

import random
from dataclasses import dataclass
from typing import Literal, get_args

import sympy as sp

from offline_tutor.equations import EquationError, Solution, classify, solve_linear
from offline_tutor.grader import Expected, GradeResult, check_answer

SkillId = Literal["3.1.one_side", "3.1.both_sides"]
SKILLS: tuple[SkillId, ...] = get_args(SkillId)

MIN_COUNT = 1
MAX_COUNT = 20
MAX_DRAWS = 100  # draws per question before giving up on a distinct one

_X0 = range(-10, 11)
_COEF = range(2, 10)
_CONST = range(-20, 21)


class QuizVerificationError(Exception):
    """A generated question failed verification, or no distinct one was found."""


@dataclass(frozen=True)
class QuizQuestion:
    id: str
    skill: SkillId
    equation: str
    prompt: str
    expected: Expected
    solution: Solution


@dataclass(frozen=True)
class QuizResult:
    question_id: str
    skill: SkillId
    grade: GradeResult
    correct: bool


def _format_side(coef: int, const: int) -> str:
    """Format coef*x + const: "3x + 5", "3x - 5", "3x", "x", "-7", "0"."""
    if coef == 0:
        return str(const)
    if coef == 1:
        text = "x"
    elif coef == -1:
        text = "-x"
    else:
        text = f"{coef}x"
    if const > 0:
        text += f" + {const}"
    elif const < 0:
        text += f" - {-const}"
    return text


def format_equation(a: int, b: int, c: int, d: int) -> str:
    """Format a*x + b = c*x + d. Use c = 0 for a constant right side."""
    return f"{_format_side(a, b)} = {_format_side(c, d)}"


def _draw(rng: random.Random, skill: SkillId) -> tuple[str, int]:
    """Draw one equation for a skill. Returns (equation, x0)."""
    x0 = rng.choice(_X0)
    if skill == "3.1.one_side":
        a = rng.choice(_COEF)
        b = rng.choice([v for v in _CONST if v != 0])
        return format_equation(a, b, 0, a * x0 + b), x0
    a = rng.choice(_COEF)
    b = rng.choice(_CONST)
    c = rng.choice([v for v in _COEF if v != a])
    return format_equation(a, b, c, (a - c) * x0 + b), x0


def _reveals_answer(text: str, x0: int) -> bool:
    """True if text shows "x = x0" as an equation (spacing ignored).

    "3x = 15", "-x = 5" and "x = 50" do not count as revealing 5.
    """
    s = text.replace(" ", "")
    target = f"x={x0}"
    start = s.find(target)
    while start != -1:
        before = s[start - 1] if start > 0 else ""
        end = start + len(target)
        after = s[end] if end < len(s) else ""
        if not (before.isalnum() or before in ")-/.") and not (
            after.isdigit() or after == "/"
        ):
            return True
        start = s.find(target, start + 1)
    return False


def _verify(equation: str, x0: int) -> tuple[Expected, Solution]:
    """Check one generated equation. Raises QuizVerificationError on any mismatch."""
    answer = sp.Integer(x0)
    try:
        solution = solve_linear(equation)
    except EquationError as exc:
        raise QuizVerificationError(f"solver rejected {equation!r}: {exc}") from exc
    if solution.outcome != "unique" or solution.answer != answer:
        raise QuizVerificationError(
            f"{equation!r}: solver gave {solution.outcome} {solution.answer}, "
            f"expected x = {x0}"
        )
    kind = classify(equation)
    if kind != "linear_one_var":
        raise QuizVerificationError(f"{equation!r} classified as {kind}")
    expected = Expected("x", "unique", answer)
    grade = check_answer(str(x0), expected)
    if grade.verdict != "correct":
        raise QuizVerificationError(
            f"{equation!r}: grader gave {grade.verdict}/{grade.code} for {x0}"
        )
    return expected, solution


def _hint_ok(solution: Solution, x0: int) -> bool:
    first = solution.steps[0]
    return not first.startswith("Answer:") and not _reveals_answer(first, x0)


def _draw_distinct(
    rng: random.Random, skill: SkillId, seen: set[str], seed: int
) -> tuple[str, Expected, Solution]:
    """Draw until a new equation with a safe hint is found (at most MAX_DRAWS)."""
    for _ in range(MAX_DRAWS):
        equation, x0 = _draw(rng, skill)
        if equation in seen:
            continue
        expected, solution = _verify(equation, x0)
        # Redraw if the first step (the hint) would give the answer away,
        # e.g. "5x = 4x + 3" whose first step ends "x = 3".
        if _hint_ok(solution, x0):
            return equation, expected, solution
    raise QuizVerificationError(
        f"no distinct question found in {MAX_DRAWS} draws (seed {seed})"
    )


def generate_quiz(
    seed: int, count: int = 5, skill: SkillId | None = None
) -> tuple[QuizQuestion, ...]:
    """Generate `count` distinct verified questions from `seed`.

    skill=None picks a template for each question. Raises ValueError for a
    count outside 1..20 or an unknown skill, and QuizVerificationError if a
    question fails verification or no distinct one is found in MAX_DRAWS.
    """
    if not MIN_COUNT <= count <= MAX_COUNT:
        raise ValueError(f"count must be {MIN_COUNT}..{MAX_COUNT}, got {count}")
    if skill is not None and skill not in SKILLS:
        raise ValueError(f"unknown skill {skill!r}")
    rng = random.Random(seed)
    seen: set[str] = set()
    questions: list[QuizQuestion] = []
    for index in range(count):
        q_skill: SkillId = rng.choice(SKILLS) if skill is None else skill
        equation, expected, solution = _draw_distinct(rng, q_skill, seen, seed)
        seen.add(equation)
        questions.append(
            QuizQuestion(
                id=f"{seed}-{index}",
                skill=q_skill,
                equation=equation,
                prompt=f"Solve for x: {equation}",
                expected=expected,
                solution=solution,
            )
        )
    return tuple(questions)


def check_quiz_answer(question: QuizQuestion, student_text: str) -> QuizResult:
    """Grade a student's answer with the shared grader, unchanged."""
    grade = check_answer(student_text, question.expected)
    return QuizResult(question.id, question.skill, grade, grade.verdict == "correct")


def hint(question: QuizQuestion) -> str:
    """The first solution step, for display only. Never used for grading."""
    return question.solution.steps[0]


def worked_solution(question: QuizQuestion) -> tuple[str, ...]:
    """All solution steps, for display only. Never used for grading."""
    return tuple(question.solution.steps)
