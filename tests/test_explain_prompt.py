"""Tests for build_explain_prompt. All questions and lesson texts are made up."""

import copy

import pytest

from offline_tutor import explain_prompt
from offline_tutor.equations import Solution, solve_linear
from offline_tutor.explain_prompt import PromptChunk, build_explain_prompt

QUESTION = "How do I solve 2x + 3 = 7?"

CHUNKS: list[PromptChunk] = [
    {
        "id": 11,
        "kind": "explanation",
        "text": "A made-up note about balancing both sides.",
    },
    {"id": 42, "kind": "example", "text": "A made-up example that subtracts first."},
]


def _solution() -> Solution:
    return solve_linear("2x + 3 = 7")


def _user(messages: list[dict[str, str]]) -> str:
    return messages[1]["content"]


def test_two_messages_system_then_user() -> None:
    messages = build_explain_prompt(QUESTION, _solution(), CHUNKS)
    assert len(messages) == 2
    assert [m["role"] for m in messages] == ["system", "user"]


def test_output_is_list_of_str_dicts() -> None:
    messages = build_explain_prompt(QUESTION, _solution(), CHUNKS)
    assert isinstance(messages, list)
    for m in messages:
        assert isinstance(m, dict)
        assert set(m) == {"role", "content"}
        assert all(isinstance(k, str) and isinstance(v, str) for k, v in m.items())


def test_system_message_sets_the_rules() -> None:
    system = build_explain_prompt(QUESTION, _solution(), CHUNKS)[0]["content"]
    lowered = system.lower()
    assert "grade 9" in lowered
    assert "only" in lowered
    assert "never change the answer" in lowered
    assert "cannot help" in lowered
    assert "#" not in system


def test_user_message_contains_question_equation_steps_answer_in_order() -> None:
    solution = _solution()
    user = _user(build_explain_prompt(QUESTION, solution, CHUNKS))
    positions = [user.index(QUESTION), user.index(solution.interpreted)]
    start = positions[-1]
    for step in solution.steps:
        pos = user.index(step, start)
        positions.append(pos)
        start = pos
    answer_line = f"{solution.variable} = {solution.answer}"
    positions.append(user.index(answer_line, start))
    positions.append(user.index(CHUNKS[0]["text"]))
    assert positions == sorted(positions)


def test_steps_are_numbered() -> None:
    solution = _solution()
    user = _user(build_explain_prompt(QUESTION, solution, CHUNKS))
    for i, step in enumerate(solution.steps, start=1):
        assert f"{i}. {step}" in user


def test_answer_outcome_in_words() -> None:
    user = _user(build_explain_prompt(QUESTION, _solution(), CHUNKS))
    assert "exactly one solution" in user


def test_no_solution_and_identity_outcomes_in_words() -> None:
    none = _user(build_explain_prompt("q", solve_linear("x + 1 = x + 2"), []))
    assert "no solution" in none
    every = _user(build_explain_prompt("q", solve_linear("x + 1 = x + 1"), []))
    assert "every number" in every


def test_chunk_ids_kinds_and_texts_appear() -> None:
    user = _user(build_explain_prompt(QUESTION, _solution(), CHUNKS))
    for chunk in CHUNKS:
        assert f"[chunk {chunk['id']}, {chunk['kind']}]" in user
        assert chunk["text"] in user
    assert user.index(CHUNKS[0]["text"]) < user.index(CHUNKS[1]["text"])


def test_empty_chunks_leaves_out_notes_section() -> None:
    user = _user(build_explain_prompt(QUESTION, _solution(), []))
    assert "Lesson notes" not in user
    assert "[chunk" not in user
    with_notes = _user(build_explain_prompt(QUESTION, _solution(), CHUNKS))
    assert "Lesson notes" in with_notes


def test_deterministic() -> None:
    solution = _solution()
    first = build_explain_prompt(QUESTION, solution, CHUNKS)
    second = build_explain_prompt(QUESTION, solution, CHUNKS)
    assert first == second


def test_inputs_not_changed() -> None:
    solution = _solution()
    chunks = copy.deepcopy(CHUNKS)
    before_chunks = copy.deepcopy(chunks)
    before_solution = copy.deepcopy(solution)
    build_explain_prompt(QUESTION, solution, chunks)
    assert chunks == before_chunks
    assert solution == before_solution


# build_lesson_prompt: lesson route, no verified solution. Invented text only.

LESSON_QUESTION = "Invented: what does it mean to keep both sides balanced?"

LESSON_CHUNKS: list[PromptChunk] = [
    {"id": 5, "kind": "explanation", "text": "An invented note about a balance."},
    {"id": 3, "kind": "example", "text": "An invented example about weights."},
    {"id": 9, "kind": "explanation", "text": "An invented closing remark."},
]

# build_explain_prompt output computed on main (e0e6516) before
# build_lesson_prompt was added.
BASELINE_QUESTION = "Invented: how do I solve 3x - 5 = 10?"
BASELINE_CHUNKS: list[PromptChunk] = [
    {
        "id": 7,
        "kind": "explanation",
        "text": "An invented note: undo adding before undoing multiplying.",
    },
    {"id": 19, "kind": "example", "text": "An invented example that divides last."},
]
BASELINE_MESSAGES = [
    {
        "role": "system",
        "content": "You are a patient Grade 9 maths tutor. Explain in simple English. "
        "Use ONLY the verified steps and the lesson notes given to you. "
        "Never change the answer and never do your own calculation. "
        "If something is not in the notes or the steps, say you cannot help with "
        "it. Keep it short. Do not use markdown headings.",
    },
    {
        "role": "user",
        "content": "Student's question: Invented: how do I solve 3x - 5 = 10?\n"
        "\n"
        "Equation as interpreted: 3x - 5 = 10\n"
        "\n"
        "Verified steps:\n"
        "1. Add 5 to both sides to move the constants to the right: 3x = 15.\n"
        "2. Divide both sides by 3: x = 5.\n"
        "3. Answer: x = 5.\n"
        "4. Check: put x = 5 into 3x - 5 = 10. Left side: 10. Right side: 10. "
        "Both sides are equal.\n"
        "\n"
        "Verified answer: x = 5 (the equation has exactly one solution)\n"
        "\n"
        "Lesson notes:\n"
        "[chunk 7, explanation]\n"
        "An invented note: undo adding before undoing multiplying.\n"
        "[chunk 19, example]\n"
        "An invented example that divides last.",
    },
]

LESSON_RULES = [
    explain_prompt.LESSON_TEXT_ONLY,
    explain_prompt.LESSON_ANSWER_FROM_TEXT,
    explain_prompt.LESSON_NO_NUMERIC_ANSWER,
    explain_prompt.LESSON_NO_CHECK_CLAIM,
]


def _lesson() -> list[dict[str, str]]:
    return explain_prompt.build_lesson_prompt(LESSON_QUESTION, LESSON_CHUNKS)


def test_lesson_prompt_has_same_structure_as_explain_prompt() -> None:
    lesson = _lesson()
    explain = build_explain_prompt(LESSON_QUESTION, _solution(), LESSON_CHUNKS)
    assert isinstance(lesson, list)
    for m in lesson:
        assert isinstance(m, dict)
        assert all(isinstance(k, str) and isinstance(v, str) for k, v in m.items())
    assert [list(m) for m in lesson] == [list(m) for m in explain]
    assert [m["role"] for m in lesson] == [m["role"] for m in explain]


def test_lesson_system_message_contains_every_rule_constant() -> None:
    system = _lesson()[0]["content"]
    for rule in LESSON_RULES:
        assert rule in system


def test_lesson_rule_constants_keep_their_meaning() -> None:
    no_numeric = explain_prompt.LESSON_NO_NUMERIC_ANSWER.lower()
    assert "never state a numeric answer" in no_numeric
    assert "solver" in no_numeric
    assert "no verified solution" in explain_prompt.LESSON_TEXT_ONLY.lower()
    assert "checked" in explain_prompt.LESSON_NO_CHECK_CLAIM.lower()


def test_lesson_prompt_has_no_verified_answer_marker_or_solution_text() -> None:
    solution = _solution()
    explain_user = _user(build_explain_prompt(LESSON_QUESTION, solution, []))
    answer_words = explain_prompt._answer_in_words(solution)
    answer_line = next(
        line for line in explain_user.split("\n") if line.endswith(answer_words)
    )
    marker = answer_line.removesuffix(answer_words)
    assert marker.strip()
    lesson = _lesson()
    lesson_lines = set(_user(lesson).split("\n"))
    solution_lines = set(explain_user.split("\n")) - lesson_lines - {""}
    assert solution_lines
    for m in lesson:
        assert marker not in m["content"]
        assert answer_words not in m["content"]
        for step in solution.steps:
            assert step not in m["content"]
        for line in solution_lines:
            assert line not in m["content"]


def test_lesson_user_message_has_question_and_chunks_in_given_order() -> None:
    user = _user(_lesson())
    positions = [user.index(LESSON_QUESTION)]
    for chunk in LESSON_CHUNKS:
        assert f"[chunk {chunk['id']}, {chunk['kind']}]" in user
        positions.append(user.index(chunk["text"]))
    assert positions == sorted(positions)


def test_lesson_prompt_is_deterministic_and_does_not_change_chunks() -> None:
    chunks = copy.deepcopy(LESSON_CHUNKS)
    before = copy.deepcopy(chunks)
    first = explain_prompt.build_lesson_prompt(LESSON_QUESTION, chunks)
    second = explain_prompt.build_lesson_prompt(LESSON_QUESTION, chunks)
    assert first == second
    assert chunks == before


def test_lesson_prompt_blank_question_raises_value_error() -> None:
    for blank in ["", "   ", "\n\t"]:
        with pytest.raises(ValueError):
            explain_prompt.build_lesson_prompt(blank, LESSON_CHUNKS)


def test_lesson_prompt_empty_chunks_raises_value_error() -> None:
    with pytest.raises(ValueError):
        explain_prompt.build_lesson_prompt(LESSON_QUESTION, [])


def test_lesson_system_message_differs_from_explain_system_message() -> None:
    explain = build_explain_prompt(LESSON_QUESTION, _solution(), LESSON_CHUNKS)
    assert _lesson()[0]["content"] != explain[0]["content"]


def test_explain_prompt_output_unchanged_from_main() -> None:
    messages = build_explain_prompt(
        BASELINE_QUESTION, solve_linear("3x - 5 = 10"), BASELINE_CHUNKS
    )
    assert messages == BASELINE_MESSAGES
