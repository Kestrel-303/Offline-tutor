"""Tutor core: turn one student question into one reply. No user interface.

Safety rule: every question is routed first. solve_linear is called only on
the solve_equation route, and a refusal never reaches the explainer. All
math in a reply comes from the equation engine; an optional explainer (a
language model, later) only adds words after the verified steps.

No language model is imported here. The explainer is passed in by the caller.
"""

import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, TypedDict

from offline_tutor.equations import Solution, solve_linear
from offline_tutor.lesson_db import SearchResult, search
from offline_tutor.router import REFUSAL_MESSAGE, Lexicon, route

ReplyKind = Literal["refusal", "solved", "lesson", "unreadable"]
Message = dict[str, str]
Explainer = Callable[[list[Message]], str]

UNREADABLE_MESSAGE = (
    "Sorry, I could not read that equation. "
    "Please type just the equation, for example: 2x + 3 = 7"
)
NOT_FOUND_MESSAGE = "I could not find that in the lesson."
EXPLAINER_HEADING = "In words:"

# Lesson route: show at most this many chunks, each cut to CHUNK_CHAR_CAP
# characters (before the ELLIPSIS, and the space before it, are added).
MAX_LESSON_CHUNKS = 2
CHUNK_CHAR_CAP = 600
ELLIPSIS = "..."


@dataclass(frozen=True)
class TutorReply:
    kind: ReplyKind
    text: str
    route_reason: str
    interpreted: str | None


# Stand-in until Ezana's explain_prompt.py is merged: Chunk and _build_prompt
# are then replaced by an import from offline_tutor.explain_prompt.
class Chunk(TypedDict):
    id: int
    kind: str
    text: str


def _build_prompt(
    question: str, solution: Solution | None, chunks: list[Chunk]
) -> list[Message]:
    parts = [f"Question: {question}"]
    if solution is not None:
        parts.append(f"Equation: {solution.interpreted}")
        parts.append("Verified steps:\n" + "\n".join(solution.steps))
    if chunks:
        parts.append("Lesson notes:\n" + "\n\n".join(c["text"] for c in chunks))
    return [
        {
            "role": "system",
            "content": (
                "You are a Grade 9 math tutor. Explain in simple English using "
                "only the verified steps and lesson notes given. Do not do new "
                "arithmetic and do not change any answer."
            ),
        },
        {"role": "user", "content": "\n\n".join(parts)},
    ]


def _explain(explainer: Explainer | None, messages: list[Message]) -> str | None:
    """Return the explainer's text, or None if absent, failing or empty."""
    if explainer is None:
        return None
    try:
        text = explainer(messages)
    except Exception:
        return None
    if not isinstance(text, str) or not text.strip():
        return None
    return text.strip()


def _answer_line(solution: Solution) -> str | None:
    if solution.outcome == "no_solution":
        return "Answer: no solution."
    if solution.outcome == "identity":
        return "Answer: every number is a solution."
    return None


def _format_solution(solution: Solution) -> str | None:
    """Interpretation, numbered steps, then the answer line; None if unusable."""
    if not solution.steps:
        return None
    if solution.outcome == "unique":
        answers = [s for s in solution.steps if s.startswith("Answer:")]
        if solution.answer is None or len(answers) != 1:
            return None
        answer = answers[0]
    else:
        answer = _answer_line(solution)
        if answer is None:
            return None
    steps = [s for s in solution.steps if s != answer]
    lines = [f"I read your equation as: {solution.interpreted}", ""]
    lines += [f"{n}. {step}" for n, step in enumerate(steps, start=1)]
    lines += ["", answer]
    return "\n".join(lines)


def _retrieve(question: str, db_path: Path) -> list[SearchResult]:
    """Search results in rank order, best first."""
    uri = Path(db_path).resolve().as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    try:
        return search(conn, question)
    finally:
        conn.close()


def _select_chunks(results: list[SearchResult]) -> list[SearchResult]:
    """The top-ranked result, plus the next one only if in the same section."""
    if not results:
        return []
    top = results[0]
    return [top, *(r for r in results[1:MAX_LESSON_CHUNKS] if r.section == top.section)]


def _strip_heading(text: str, heading: str) -> str:
    """Drop the heading from the start of text (whitespace collapsed).

    Every chunk text begins with its own heading, either as its own first
    line or followed by the body on the same line; the reply prints the
    heading separately, so this keeps it from showing twice. A heading that
    runs on into the same word (no space after it) is not removed.
    """
    first, _, rest = text.partition("\n")
    collapsed_heading = " ".join(heading.split())
    if " ".join(first.split()) == collapsed_heading:
        return rest
    collapsed = " ".join(text.split())
    if collapsed_heading and collapsed.startswith(collapsed_heading):
        after = collapsed[len(collapsed_heading) :]
        if not after or after.startswith(" "):
            return after[1:]
    return text


def _is_step_number(text: str, i: int) -> bool:
    """True if the token just before text[i] is a step number.

    That is digits only, and either the first token of text or right after
    the word "Step" (any case). text has single spaces only.
    """
    start = text.rfind(" ", 0, i) + 1
    token = text[start:i]
    if not (token.isascii() and token.isdigit()):
        return False
    if start == 0:
        return True
    before = text[text.rfind(" ", 0, start - 1) + 1 : start - 1]
    return before.lower() == "step"


def _block(heading: str, body: str) -> str:
    """The heading line, then the body on the next line if there is one."""
    return f"{heading}\n{body}" if body else heading


def _trim(text: str, cap: int = CHUNK_CHAR_CAP) -> str:
    """Collapse whitespace, then cut to cap at a sentence end or a space.

    A cut at a sentence end gives "<sentence> ..." (no four dots in a row);
    a cut at a space or at the cap gives "<words>...". The stop after a step
    number ("Step 2.") is not a sentence end.
    """
    text = " ".join(text.split())
    if len(text) <= cap:
        return text
    sentence_end = max(
        (
            i + 1
            for i in range(cap)
            if text[i] in ".!?"
            and (i + 1 == len(text) or text[i + 1] == " ")
            and not _is_step_number(text, i)
        ),
        default=0,
    )
    if sentence_end > cap / 2:
        return f"{text[:sentence_end]} {ELLIPSIS}"
    space = text.rfind(" ", 0, cap + 1)
    cut = space if space > 0 else cap
    return text[:cut].rstrip() + ELLIPSIS


def _with_words(text: str, words: str | None) -> str:
    return text if words is None else f"{text}\n\n{EXPLAINER_HEADING}\n{words}"


def answer(
    question: str,
    lexicon: Lexicon,
    db_path: Path,
    explainer: Explainer | None = None,
) -> TutorReply:
    """Route the question, then refuse, solve or show lesson notes."""
    decision = route(question, lexicon)
    reason = decision.reason

    if decision.route == "solve_equation":
        try:
            solution = solve_linear(question)
        except Exception:
            return TutorReply("unreadable", UNREADABLE_MESSAGE, reason, None)
        text = _format_solution(solution)
        if text is None:
            return TutorReply("unreadable", UNREADABLE_MESSAGE, reason, None)
        words = _explain(explainer, _build_prompt(question, solution, []))
        return TutorReply(
            "solved", _with_words(text, words), reason, solution.interpreted
        )

    if decision.route == "explain_lesson":
        results = _select_chunks(_retrieve(question, db_path))
        if not results:
            return TutorReply("lesson", NOT_FOUND_MESSAGE, reason, None)
        blocks = [
            _block(r.heading, _trim(_strip_heading(r.text, r.heading))) for r in results
        ]
        notes = "\n\n".join(blocks)
        # Chunk has no heading field, so the explainer gets it in the text.
        chunks: list[Chunk] = [
            {"id": r.chunk_id, "kind": r.kind, "text": b}
            for r, b in zip(results, blocks, strict=True)
        ]
        words = _explain(explainer, _build_prompt(question, None, chunks))
        return TutorReply("lesson", _with_words(notes, words), reason, None)

    return TutorReply("refusal", REFUSAL_MESSAGE, reason, None)
