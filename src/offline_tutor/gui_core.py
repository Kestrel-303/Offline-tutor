"""GUI core: what the screen shows for one question. No user interface here.

This module must not import gradio, so the gates (pytest, ruff, pyright) run
without it. scripts/tutor_gui.py builds the screen and calls ask() and
format_result(). No model yet: answer() is called with no explainer.
"""

from dataclasses import dataclass
from pathlib import Path

from offline_tutor.router import Lexicon, build_lexicon
from offline_tutor.tutor import ReplyKind, answer

TITLE = "Offline Math Tutor: Linear Equations"
FOOTER = "This tutor is designed for offline use and needs no internet connection."

# Made-up examples: an equation to solve, an off-topic question and a
# lesson-style question.
EXAMPLES = (
    "3x - 5 = 10",
    "Who will win the football match on Saturday?",
    "What is a linear equation in one variable?",
)

LABELS: dict[ReplyKind, str] = {
    "solved": "Solved",
    "refusal": "Refused",
    "lesson": "From the lesson",
    "unreadable": "Could not read",
}
EMPTY_LABEL = "Type a question"
EMPTY_MESSAGE = "Please type a question about linear equations, then press Submit."


@dataclass(frozen=True)
class Tutor:
    """What answer() needs, loaded once when the screen starts."""

    lexicon: Lexicon
    db_path: Path


@dataclass(frozen=True)
class GuiResult:
    label: str
    text: str
    interpreted: str | None


def load(db_path: Path) -> Tutor:
    """Build the lexicon from the lesson database, as tutor_terminal.py does."""
    return Tutor(build_lexicon(db_path), db_path)


def ask(tutor: Tutor, question: str) -> GuiResult:
    """One reply for the screen; an empty question never reaches answer()."""
    question = question.strip()
    if not question:
        return GuiResult(EMPTY_LABEL, EMPTY_MESSAGE, None)
    reply = answer(question, tutor.lexicon, tutor.db_path)
    return GuiResult(LABELS[reply.kind], reply.text, reply.interpreted)


def format_result(result: GuiResult) -> str:
    """The label, then the interpreted equation if any, then the reply text."""
    lines = [result.label]
    if result.interpreted is not None:
        lines.append(f"Interpreted as: {result.interpreted}")
    return "\n".join(lines) + "\n\n" + result.text
