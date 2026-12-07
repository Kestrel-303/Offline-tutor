"""Tests for the GUI core (no gradio, no model, no database).

answer() is replaced by fakes; every reply text is made up.
"""

import sys
from pathlib import Path

import pytest

import offline_tutor.gui_core as gui_core
from offline_tutor.gui_core import GuiResult, Tutor, ask, format_result
from offline_tutor.router import REFUSAL_MESSAGE, Lexicon
from offline_tutor.tutor import ReplyKind, TutorReply

LEXICON = Lexicon(frozenset(), frozenset())
TUTOR = Tutor(LEXICON, Path("unused.db"))


def _fake_answer(
    monkeypatch: pytest.MonkeyPatch,
    kind: ReplyKind,
    text: str,
    interpreted: str | None = None,
) -> list[str]:
    """Make answer() return one fixed reply; return the questions it saw."""
    seen: list[str] = []

    def fake(question: str, lexicon: Lexicon, db_path: Path) -> TutorReply:
        assert lexicon is LEXICON
        assert db_path == Path("unused.db")
        seen.append(question)
        return TutorReply(kind, text, "made_up_reason", interpreted)

    monkeypatch.setattr(gui_core, "answer", fake)
    return seen


def test_core_imports_without_gradio() -> None:
    assert "gradio" not in sys.modules
    assert gui_core.ask is ask


def test_solved_label_and_interpreted(monkeypatch: pytest.MonkeyPatch) -> None:
    _fake_answer(monkeypatch, "solved", "Made up steps.", "9x + 1 = 10")
    result = ask(TUTOR, "9x + 1 = 10")
    assert result == GuiResult("Solved", "Made up steps.", "9x + 1 = 10")


def test_refusal_text_passed_through(monkeypatch: pytest.MonkeyPatch) -> None:
    _fake_answer(monkeypatch, "refusal", REFUSAL_MESSAGE)
    result = ask(TUTOR, "made up off-topic question")
    assert result.label == "Refused"
    assert result.text == REFUSAL_MESSAGE == "I can't help with that"
    assert result.interpreted is None


def test_lesson_label(monkeypatch: pytest.MonkeyPatch) -> None:
    text = "Made up heading\nMade up body."
    _fake_answer(monkeypatch, "lesson", text)
    result = ask(TUTOR, "made up lesson question")
    assert result == GuiResult("From the lesson", text, None)


def test_unreadable_label(monkeypatch: pytest.MonkeyPatch) -> None:
    _fake_answer(monkeypatch, "unreadable", "Made up unreadable message.")
    assert ask(TUTOR, "made up = =").label == "Could not read"


def test_every_reply_kind_has_a_label() -> None:
    assert set(gui_core.LABELS) == {"solved", "refusal", "lesson", "unreadable"}


@pytest.mark.parametrize("question", ["", " ", "\t\n  "])
def test_empty_question_does_not_call_answer(
    monkeypatch: pytest.MonkeyPatch, question: str
) -> None:
    def no_answer(*args: object) -> TutorReply:
        raise AssertionError("answer() must not be called for an empty question")

    monkeypatch.setattr(gui_core, "answer", no_answer)
    result = ask(TUTOR, question)
    assert result == GuiResult(gui_core.EMPTY_LABEL, gui_core.EMPTY_MESSAGE, None)


def test_question_is_stripped(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = _fake_answer(monkeypatch, "lesson", "Made up.")
    ask(TUTOR, "  made up question \n")
    assert seen == ["made up question"]


def test_format_does_not_repeat_interpreted() -> None:
    result = GuiResult("Solved", "Made up steps.", "9x + 1 = 10")
    assert format_result(result) == "Solved\n\nMade up steps."
    assert "Interpreted as" not in format_result(result)


def test_format_without_interpreted() -> None:
    result = GuiResult("Refused", REFUSAL_MESSAGE, None)
    assert format_result(result) == "Refused\n\n" + REFUSAL_MESSAGE
    assert "Interpreted as" not in format_result(result)


def test_load_builds_lexicon_from_db_path(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[Path] = []

    def fake_build(db_path: Path) -> Lexicon:
        seen.append(db_path)
        return LEXICON

    monkeypatch.setattr(gui_core, "build_lexicon", fake_build)
    tutor = gui_core.load(Path("made_up.db"))
    assert seen == [Path("made_up.db")]
    assert tutor == Tutor(LEXICON, Path("made_up.db"))


def test_examples_and_footer() -> None:
    assert len(gui_core.EXAMPLES) == 3
    assert "offline" in gui_core.FOOTER
    assert "internet" in gui_core.FOOTER
