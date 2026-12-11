"""Build chat messages that ask a small local model to explain a verified solution.

Fixed interface (docs/collaboration.md): build_explain_prompt(question, solution,
chunks). The model only explains steps SymPy already verified; it never does math.
Pure: no I/O, no model, no randomness, inputs are not mutated.
"""

from typing import TypedDict

from offline_tutor.equations import Solution


class PromptChunk(TypedDict):
    id: int
    kind: str
    text: str


SYSTEM_PROMPT = (
    "You are a patient Grade 9 maths tutor. "
    "Explain in simple English. "
    "Use ONLY the verified steps and the lesson notes given to you. "
    "Never change the answer and never do your own calculation. "
    "If something is not in the notes or the steps, say you cannot help with it. "
    "Keep it short. Do not use markdown headings."
)


def _answer_in_words(solution: Solution) -> str:
    if solution.outcome == "unique":
        return (
            f"{solution.variable} = {solution.answer} "
            "(the equation has exactly one solution)"
        )
    if solution.outcome == "no_solution":
        return "The equation has no solution."
    return "The equation is true for every number, so every number is a solution."


def build_explain_prompt(
    question: str, solution: Solution, chunks: list[PromptChunk]
) -> list[dict[str, str]]:
    lines = [
        f"Student's question: {question}",
        "",
        f"Equation as interpreted: {solution.interpreted}",
        "",
        "Verified steps:",
    ]
    lines.extend(f"{i}. {step}" for i, step in enumerate(solution.steps, start=1))
    lines.extend(["", f"Verified answer: {_answer_in_words(solution)}"])
    if chunks:
        lines.extend(["", "Lesson notes:"])
        for chunk in chunks:
            lines.append(f"[chunk {chunk['id']}, {chunk['kind']}]")
            lines.append(chunk["text"])
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": "\n".join(lines)},
    ]


# Lesson route: no verified solution exists, so the model must not give answers.
LESSON_TEXT_ONLY = "You have lesson text only and no verified solution."
LESSON_ANSWER_FROM_TEXT = (
    "Answer only from the lesson text given to you. "
    "If the lesson text does not cover the question, say so briefly."
)
LESSON_NO_NUMERIC_ANSWER = (
    "Never state a numeric answer to any equation, "
    "because those answers come only from the solver."
)
LESSON_NO_CHECK_CLAIM = "Do not claim that anything was checked."

LESSON_SYSTEM_PROMPT = " ".join(
    [
        "You are a patient Grade 9 maths tutor.",
        "Explain in simple English.",
        LESSON_TEXT_ONLY,
        LESSON_ANSWER_FROM_TEXT,
        LESSON_NO_NUMERIC_ANSWER,
        LESSON_NO_CHECK_CLAIM,
        "Keep it short. Do not use markdown headings.",
    ]
)


def build_lesson_prompt(
    question: str, chunks: list[PromptChunk]
) -> list[dict[str, str]]:
    """Build messages for a lesson question that has no verified solution.

    Raises ValueError for a blank question, and for empty chunks because a
    lesson prompt without lesson text invites the model to answer from memory.
    """
    if not question.strip():
        raise ValueError("question is blank")
    if not chunks:
        raise ValueError("chunks is empty; the lesson route needs lesson text")
    lines = [f"Student's question: {question}", "", "Lesson notes:"]
    for chunk in chunks:
        lines.append(f"[chunk {chunk['id']}, {chunk['kind']}]")
        lines.append(chunk["text"])
    return [
        {"role": "system", "content": LESSON_SYSTEM_PROMPT},
        {"role": "user", "content": "\n".join(lines)},
    ]
