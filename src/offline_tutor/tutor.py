"""Tutor core: turn one student question into one reply. No user interface.

Safety rule: every question is routed first. solve_linear is called only on
the solve_equation route, and a refusal never reaches the explainer. All
math in a reply comes from the equation engine; an optional explainer (a
language model, later) only adds words after the verified steps.

No language model is imported here. The explainer is passed in by the caller.
"""

import re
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

# Lesson route: show at most this many chunks, each one whole (chunk.py
# already keeps a chunk at most HARD_MAX = 1500 characters).
MAX_LESSON_CHUNKS = 2

# Explainer budget. The prompt sent to the model must leave room for the
# answer inside the context window. N_CTX is the only context size in the
# repo (scripts/llama_smoke_test.py); ANSWER_TOKENS covers that script's
# max_tokens of 200 with some spare. Tokens are estimated, not counted:
# CHARS_PER_TOKEN = 2 is deliberately low (English prose is about 4
# characters per token, but Qwen2.5 makes every digit its own token), and
# MESSAGE_OVERHEAD_TOKENS covers the chat-format markers around each message.
N_CTX = 2048
ANSWER_TOKENS = 256
PROMPT_TOKEN_BUDGET = N_CTX - ANSWER_TOKENS
CHARS_PER_TOKEN = 2
MESSAGE_OVERHEAD_TOKENS = 8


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


def _block(heading: str, body: str) -> str:
    """The heading line, then the body on the next line if there is one."""
    return f"{heading}\n{body}" if body else heading


def _paragraphs(text: str) -> list[str]:
    """Paragraphs split at blank lines, each with whitespace collapsed."""
    paras = (" ".join(p.split()) for p in re.split(r"\n\s*\n", text))
    return [p for p in paras if p]


def _estimate_tokens(messages: list[Message]) -> int:
    """A deliberately high token estimate for a prompt (see CHARS_PER_TOKEN)."""
    return sum(
        -(-len(m["content"]) // CHARS_PER_TOKEN) + MESSAGE_OVERHEAD_TOKENS
        for m in messages
    )


def _fit_chunks(
    question: str, results: list[SearchResult], bodies: list[list[str]]
) -> list[Chunk]:
    """The lesson notes for the explainer, cut to fit PROMPT_TOKEN_BUDGET.

    Paragraphs are added in rank order (all of the top chunk, then the next
    chunk) until the next one would not fit; nothing after it is sent. Cuts
    are only ever between paragraphs. If not even the top heading and its
    first paragraph fit, the list is empty.
    """
    chunks: list[Chunk] = []

    def fits(extra: Chunk) -> bool:
        prompt = _build_prompt(question, None, [*chunks, extra])
        return _estimate_tokens(prompt) <= PROMPT_TOKEN_BUDGET

    for r, paras in zip(results, bodies, strict=True):
        kept: list[str] = []
        for para in paras:
            if not fits(_chunk(r, [*kept, para])):
                break
            kept.append(para)
        if not kept and (paras or not fits(_chunk(r, []))):
            break
        chunks.append(_chunk(r, kept))
        if len(kept) < len(paras):
            break
    return chunks


def _chunk(r: SearchResult, paras: list[str]) -> Chunk:
    # Chunk has no heading field, so the explainer gets it in the text.
    return {
        "id": r.chunk_id,
        "kind": r.kind,
        "text": _block(r.heading, " ".join(paras)),
    }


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
        # Each chunk is shown whole; only the explainer's copy may be cut.
        bodies = [_paragraphs(_strip_heading(r.text, r.heading)) for r in results]
        notes = "\n\n".join(
            _block(r.heading, " ".join(paras))
            for r, paras in zip(results, bodies, strict=True)
        )
        chunks = _fit_chunks(question, results, bodies)
        words = (
            _explain(explainer, _build_prompt(question, None, chunks))
            if chunks
            else None
        )
        return TutorReply("lesson", _with_words(notes, words), reason, None)

    return TutorReply("refusal", REFUSAL_MESSAGE, reason, None)
