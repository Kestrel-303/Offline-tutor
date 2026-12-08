"""Tests for trimming the lesson route (no model, no database).

Routing and retrieval are replaced by fakes; every chunk text is made up.
"""

from pathlib import Path

import pytest

import offline_tutor.tutor as tutor
from offline_tutor.lesson_db import SearchResult
from offline_tutor.router import REFUSAL_MESSAGE, Lexicon, RouteDecision
from offline_tutor.tutor import CHUNK_CHAR_CAP, ELLIPSIS, answer

LEXICON = Lexicon(frozenset(), frozenset())
DB_PATH = Path("unused.db")


def _result(chunk_id: int, section: str, text: str) -> SearchResult:
    heading = f"Made up heading {chunk_id}"
    return SearchResult(
        chunk_id, -1.0, 1.0, section, heading, "explanation", 1, 1, text
    )


def _fake_lesson(monkeypatch: pytest.MonkeyPatch, results: list[SearchResult]) -> None:
    """Route every question to the lesson and retrieve the given results."""
    monkeypatch.setattr(
        tutor, "route", lambda q, lex: RouteDecision("explain_lesson", "lesson_match")
    )
    monkeypatch.setattr(tutor, "_retrieve", lambda q, db: list(results))


def test_one_short_chunk_is_shown_whole(monkeypatch: pytest.MonkeyPatch) -> None:
    results = [_result(1, "S1", "Alpha made up note. Beta made up note.")]
    _fake_lesson(monkeypatch, results)
    reply = answer("made up question", LEXICON, DB_PATH)
    assert reply.kind == "lesson"
    assert reply.text == "Made up heading 1\nAlpha made up note. Beta made up note."


def test_three_same_section_chunks_give_two(monkeypatch: pytest.MonkeyPatch) -> None:
    results = [
        _result(7, "S1", "First ranked made up."),
        _result(3, "S1", "Second ranked made up."),
        _result(5, "S1", "Third ranked made up."),
    ]
    _fake_lesson(monkeypatch, results)
    text = answer("made up question", LEXICON, DB_PATH).text
    assert "First ranked made up." in text
    assert "Second ranked made up." in text
    assert "Third ranked made up." not in text
    # Rank order is kept: the top-ranked chunk comes first.
    assert text.index("First ranked") < text.index("Second ranked")


def test_second_chunk_from_other_section_is_dropped(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    results = [
        _result(1, "S1", "Top made up."),
        _result(2, "S2", "Other section made up."),
        _result(3, "S1", "Same section but third made up."),
    ]
    _fake_lesson(monkeypatch, results)
    text = answer("made up question", LEXICON, DB_PATH).text
    assert text == "Made up heading 1\nTop made up."


def test_explainer_sees_only_shown_trimmed_chunks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    long_text = "Made up words go here. " * 60
    results = [_result(1, "S1", long_text), _result(2, "S2", "Hidden made up.")]
    _fake_lesson(monkeypatch, results)
    seen: list[str] = []

    def explainer(messages: list[dict[str, str]]) -> str:
        seen.append(messages[-1]["content"])
        return "Made up words."

    answer("made up question", LEXICON, DB_PATH, explainer)
    assert len(seen) == 1
    assert "Hidden made up." not in seen[0]
    assert tutor._trim(long_text) in seen[0]
    assert long_text.strip() not in seen[0]


def test_trim_cuts_at_last_sentence_end_past_half() -> None:
    first = "a" * 350 + "."
    second = " " + "b" * 200 + "."
    text = first + second + " " + "c" * 300
    trimmed = tutor._trim(text)
    assert trimmed == first + second + " " + ELLIPSIS
    assert len(trimmed) - len(" " + ELLIPSIS) <= CHUNK_CHAR_CAP


def test_sentence_end_cut_has_space_before_ellipsis() -> None:
    text = "Made up step one. " + "Made up step two goes on. " * 30
    trimmed = tutor._trim(text)
    assert trimmed.endswith("on. " + ELLIPSIS)
    assert "...." not in trimmed
    assert text.startswith(trimmed[: -len(" " + ELLIPSIS)])


def test_space_cut_has_no_space_before_ellipsis() -> None:
    text = "Made up opening. " + "made up words without a stop " * 30
    trimmed = tutor._trim(text)
    assert trimmed.endswith(ELLIPSIS)
    body = trimmed[: -len(ELLIPSIS)]
    assert not body.endswith(" ")
    assert body.endswith(("made", "up", "words", "without", "a", "stop"))
    assert text.startswith(body)


def test_trim_cuts_at_space_when_sentence_end_is_early() -> None:
    words = " ".join(["word"] * 200)  # 999 characters, no sentence end
    text = "Short. " + words
    trimmed = tutor._trim(text)
    assert trimmed.endswith(ELLIPSIS)
    body = trimmed[: -len(ELLIPSIS)]
    assert len(body) <= CHUNK_CHAR_CAP
    assert body.endswith("word")
    assert len(body) > CHUNK_CHAR_CAP - len(" word")
    assert text.startswith(body)


def test_trim_ignores_decimal_point_as_sentence_end() -> None:
    text = "x" * 400 + " 2.5 " + "y " * 200
    trimmed = tutor._trim(text)
    assert trimmed.endswith(ELLIPSIS)
    assert not trimmed.endswith("2." + ELLIPSIS)
    assert not trimmed.endswith("2. " + ELLIPSIS)
    assert len(trimmed) - len(ELLIPSIS) <= CHUNK_CHAR_CAP


@pytest.mark.parametrize("word", ["Step", "step", "STEP"])
def test_trim_skips_step_number_for_earlier_sentence_end(word: str) -> None:
    first = "a" * 350 + "."
    text = first + " " + "b" * 100 + f" {word} 2. " + "c" * 300
    trimmed = tutor._trim(text)
    assert trimmed == first + " " + ELLIPSIS
    assert not trimmed.endswith("2. " + ELLIPSIS)


def test_trim_skips_step_number_for_space_cut() -> None:
    text = "a" * 400 + " Step 2. " + "c " * 200
    trimmed = tutor._trim(text)
    assert not trimmed.endswith("Step 2. " + ELLIPSIS)
    assert not trimmed.endswith("Step 2." + ELLIPSIS)
    assert trimmed.endswith("c" + ELLIPSIS)
    body = trimmed[: -len(ELLIPSIS)]
    assert len(body) <= CHUNK_CHAR_CAP
    assert text.startswith(body)


def test_trim_skips_number_as_first_token() -> None:
    text = "123456789. made up words"
    assert tutor._trim(text, cap=16) == "123456789. made" + ELLIPSIS


def test_trim_keeps_sentence_ending_in_a_number() -> None:
    first = "a" * 350 + " so x = 4."
    text = first + " Next " + "e " * 200
    assert tutor._trim(text) == first + " " + ELLIPSIS


def test_trim_with_no_space_cuts_at_cap() -> None:
    trimmed = tutor._trim("z" * (CHUNK_CHAR_CAP + 50))
    assert trimmed == "z" * CHUNK_CHAR_CAP + ELLIPSIS


def test_text_at_cap_is_unchanged() -> None:
    text = "q" * (CHUNK_CHAR_CAP - 1) + "."
    assert tutor._trim(text) == text


def test_whitespace_is_collapsed(monkeypatch: pytest.MonkeyPatch) -> None:
    results = [_result(1, "S1", "  Made\n\nup \t note\r\n  with   gaps.  ")]
    _fake_lesson(monkeypatch, results)
    text = answer("made up question", LEXICON, DB_PATH).text
    assert text == "Made up heading 1\nMade up note with gaps."


def _headed(chunk_id: int, section: str, body: str) -> SearchResult:
    """A result whose text begins with its own heading line, as chunk.py makes."""
    heading = f"Made up heading {chunk_id}"
    return _result(chunk_id, section, f"{heading}\n{body}")


def test_heading_line_is_shown_once(monkeypatch: pytest.MonkeyPatch) -> None:
    results = [
        _headed(1, "S1", "First made up body."),
        _headed(2, "S1", "Second made up body."),
    ]
    _fake_lesson(monkeypatch, results)
    text = answer("made up question", LEXICON, DB_PATH).text
    assert text == (
        "Made up heading 1\nFirst made up body.\n\n"
        "Made up heading 2\nSecond made up body."
    )
    assert text.count("Made up heading 1") == 1
    assert text.count("Made up heading 2") == 1


def test_heading_match_ignores_extra_whitespace(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    results = [_result(4, "S1", "  Made  up\theading 4 \r\nMade up body.")]
    _fake_lesson(monkeypatch, results)
    text = answer("made up question", LEXICON, DB_PATH).text
    assert text == "Made up heading 4\nMade up body."


def test_heading_does_not_count_against_cap(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    body = "w" * CHUNK_CHAR_CAP
    results = [_headed(1, "S1", body)]
    _fake_lesson(monkeypatch, results)
    text = answer("made up question", LEXICON, DB_PATH).text
    # A body exactly at the cap is shown whole, with no ellipsis.
    assert text == "Made up heading 1\n" + body
    assert ELLIPSIS not in text


def test_long_body_is_cut_against_cap_alone(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    body = "z" * (CHUNK_CHAR_CAP + 50)
    results = [_headed(1, "S1", body)]
    _fake_lesson(monkeypatch, results)
    text = answer("made up question", LEXICON, DB_PATH).text
    assert text == "Made up heading 1\n" + "z" * CHUNK_CHAR_CAP + ELLIPSIS


def test_heading_prefix_of_first_line_is_stripped(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    results = [_result(1, "S1", "Made up heading 1 extra\nMade up body.")]
    _fake_lesson(monkeypatch, results)
    text = answer("made up question", LEXICON, DB_PATH).text
    assert text == "Made up heading 1\nextra Made up body."


def test_heading_on_same_line_is_shown_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    results = [
        _result(1, "S1", "Made up heading 1 First made up body."),
        _result(2, "S1", "  Made up\theading 2   Second made up body."),
    ]
    _fake_lesson(monkeypatch, results)
    text = answer("made up question", LEXICON, DB_PATH).text
    assert text == (
        "Made up heading 1\nFirst made up body.\n\n"
        "Made up heading 2\nSecond made up body."
    )


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Made up heading 1\nMade up body.", "Made up body."),
        ("Made up heading 1 Made up body.", "Made up body."),
        ("Made up\nheading 1 Made up body.", "Made up body."),
        ("Made up heading 1", ""),
    ],
)
def test_strip_heading_both_forms(text: str, expected: str) -> None:
    assert tutor._strip_heading(text, "Made up heading 1") == expected


@pytest.mark.parametrize(
    "text",
    [
        "Made up heading 1extra made up body.",
        "Made up heading 12 made up body.",
        "Other made up line\nMade up heading 1 made up body.",
    ],
)
def test_heading_running_into_a_word_is_kept(text: str) -> None:
    assert tutor._strip_heading(text, "Made up heading 1") == text


def test_same_word_heading_prefix_is_shown(monkeypatch: pytest.MonkeyPatch) -> None:
    results = [_result(1, "S1", "Made up heading 1extra made up body.")]
    _fake_lesson(monkeypatch, results)
    text = answer("made up question", LEXICON, DB_PATH).text
    assert text == "Made up heading 1\nMade up heading 1extra made up body."


def test_empty_body_shows_only_heading(monkeypatch: pytest.MonkeyPatch) -> None:
    results = [_headed(1, "S1", "  \n "), _headed(2, "S1", "Made up body.")]
    _fake_lesson(monkeypatch, results)
    text = answer("made up question", LEXICON, DB_PATH).text
    assert text == "Made up heading 1\n\nMade up heading 2\nMade up body."


def test_heading_only_text_shows_only_heading(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    results = [_result(1, "S1", "Made up heading 1")]
    _fake_lesson(monkeypatch, results)
    text = answer("made up question", LEXICON, DB_PATH).text
    assert text == "Made up heading 1"


def test_explainer_gets_each_heading_once(monkeypatch: pytest.MonkeyPatch) -> None:
    results = [
        _headed(1, "S1", "First made up body."),
        _headed(2, "S1", "Second made up body."),
    ]
    _fake_lesson(monkeypatch, results)
    seen: list[str] = []

    def explainer(messages: list[dict[str, str]]) -> str:
        seen.append(messages[-1]["content"])
        return "Made up words."

    answer("made up question", LEXICON, DB_PATH, explainer)
    assert len(seen) == 1
    assert seen[0].count("Made up heading 1") == 1
    assert seen[0].count("Made up heading 2") == 1
    assert "Made up heading 1\nFirst made up body." in seen[0]
    assert "Made up heading 2\nSecond made up body." in seen[0]


def test_empty_retrieval_still_not_found(monkeypatch: pytest.MonkeyPatch) -> None:
    _fake_lesson(monkeypatch, [])

    def explainer(messages: list[dict[str, str]]) -> str:
        raise AssertionError("explainer must not be called without chunks")

    reply = answer("made up question", LEXICON, DB_PATH, explainer)
    assert reply.kind == "lesson"
    assert reply.text == tutor.NOT_FOUND_MESSAGE
    assert reply.route_reason == "lesson_match"
    assert reply.interpreted is None


def test_solve_reply_is_unchanged(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        tutor,
        "route",
        lambda q, lex: RouteDecision("solve_equation", "equation_detected"),
    )

    def no_retrieval(q: str, db: Path) -> list[SearchResult]:
        raise AssertionError("solve route must not retrieve")

    monkeypatch.setattr(tutor, "_retrieve", no_retrieval)
    reply = answer("2x + 3 = 7", LEXICON, DB_PATH)
    assert reply.kind == "solved"
    assert reply.interpreted == "2x + 3 = 7"
    assert reply.text.startswith("I read your equation as: 2x + 3 = 7\n\n1. ")
    assert reply.text.endswith("\n\nAnswer: x = 2.")
    assert ELLIPSIS not in reply.text


def test_refusal_reply_is_unchanged(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        tutor, "route", lambda q, lex: RouteDecision("refuse", "inequality_sign")
    )
    reply = answer("made up question", LEXICON, DB_PATH)
    assert reply.kind == "refusal"
    assert reply.text == REFUSAL_MESSAGE == "I can't help with that"
    assert reply.interpreted is None
