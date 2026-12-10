"""Tests for answer_stream with fake streaming explainers (no model, no database).

Routing and retrieval are replaced by fakes; every text is made up.
"""

from collections.abc import Iterator, Sequence
from pathlib import Path

import pytest

import offline_tutor.tutor as tutor
from offline_tutor.equations import solve_linear
from offline_tutor.explain_prompt import build_explain_prompt
from offline_tutor.lesson_db import SearchResult
from offline_tutor.router import REFUSAL_MESSAGE, Lexicon, RouteDecision
from offline_tutor.tutor import (
    EXPLAINER_HEADING,
    StreamingExplainer,
    TutorReply,
    answer,
    answer_stream,
)

LEXICON = Lexicon(frozenset(), frozenset())
DB_PATH = Path("unused.db")
EQUATION = "2x + 3 = 7"
PIECES = ["Made ", "up ", "words."]


def _fake_route(monkeypatch: pytest.MonkeyPatch, decision: RouteDecision) -> None:
    monkeypatch.setattr(tutor, "route", lambda q, lex: decision)


def _solve(monkeypatch: pytest.MonkeyPatch) -> None:
    _fake_route(monkeypatch, RouteDecision("solve_equation", "equation_detected"))


def _lesson(monkeypatch: pytest.MonkeyPatch, text: str) -> None:
    _fake_route(monkeypatch, RouteDecision("explain_lesson", "lesson_match"))
    result = SearchResult(
        1, -1.0, 1.0, "S1", "Made up heading 1", "explanation", 1, 1, text
    )
    monkeypatch.setattr(tutor, "_retrieve", lambda q, db: [result])


def _streamer(
    pieces: Sequence[object], seen: list[list[dict[str, str]]]
) -> StreamingExplainer:
    def explainer(messages: list[dict[str, str]]) -> Iterator[str]:
        seen.append(messages)
        for piece in pieces:
            if isinstance(piece, Exception):
                raise piece
            yield piece  # type: ignore[misc]  # non-strings test bad pieces

    return explainer


def _texts(replies: list[TutorReply]) -> list[str]:
    return [r.text for r in replies]


def test_first_reply_has_no_words_then_words_grow(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _solve(monkeypatch)
    replies = list(answer_stream(EQUATION, LEXICON, DB_PATH, _streamer(PIECES, [])))
    plain = answer(EQUATION, LEXICON, DB_PATH)
    assert replies[0] == plain
    texts = _texts(replies)
    assert texts[1:] == [
        f"{plain.text}\n\n{EXPLAINER_HEADING}\nMade",
        f"{plain.text}\n\n{EXPLAINER_HEADING}\nMade up",
        f"{plain.text}\n\n{EXPLAINER_HEADING}\nMade up words.",
    ]
    assert all(r.kind == "solved" for r in replies)
    assert all(r.interpreted == plain.interpreted for r in replies)


def test_last_reply_matches_non_streaming_answer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _solve(monkeypatch)
    streamed = list(answer_stream(EQUATION, LEXICON, DB_PATH, _streamer(PIECES, [])))
    whole = answer(EQUATION, LEXICON, DB_PATH, lambda m: "".join(PIECES))
    assert streamed[-1] == whole


def test_solve_route_streams_from_build_explain_prompt(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _solve(monkeypatch)
    seen: list[list[dict[str, str]]] = []
    list(answer_stream(EQUATION, LEXICON, DB_PATH, _streamer(PIECES, seen)))
    assert seen == [build_explain_prompt(EQUATION, solve_linear(EQUATION), [])]


def test_lesson_route_streams_same_prompt_as_answer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _lesson(monkeypatch, "Made up heading 1\nOne made up.\n\nTwo made up.")
    streamed_seen: list[list[dict[str, str]]] = []
    plain_seen: list[list[dict[str, str]]] = []

    def plain(messages: list[dict[str, str]]) -> str:
        plain_seen.append(messages)
        return "".join(PIECES)

    replies = list(
        answer_stream("made up", LEXICON, DB_PATH, _streamer(PIECES, streamed_seen))
    )
    whole = answer("made up", LEXICON, DB_PATH, plain)
    assert streamed_seen == plain_seen
    assert replies[0] == answer("made up", LEXICON, DB_PATH)
    assert replies[-1] == whole
    assert replies[0].text == "Made up heading 1\nOne made up.\n\nTwo made up."


def test_first_reply_comes_before_explainer_is_called(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _solve(monkeypatch)
    seen: list[list[dict[str, str]]] = []
    stream = answer_stream(EQUATION, LEXICON, DB_PATH, _streamer(PIECES, seen))
    first = next(stream)
    assert EXPLAINER_HEADING not in first.text
    assert seen == []
    list(stream)
    assert len(seen) == 1


def test_refusal_yields_once_and_never_calls_explainer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _fake_route(monkeypatch, RouteDecision("refuse", "inequality_sign"))
    seen: list[list[dict[str, str]]] = []
    replies = list(answer_stream("made up", LEXICON, DB_PATH, _streamer(PIECES, seen)))
    assert replies == [TutorReply("refusal", REFUSAL_MESSAGE, "inequality_sign", None)]
    assert seen == []


def test_lesson_too_big_for_budget_never_calls_explainer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _lesson(monkeypatch, "Made up heading 1\n" + "made up " * 2000)
    seen: list[list[dict[str, str]]] = []
    replies = list(answer_stream("made up", LEXICON, DB_PATH, _streamer(PIECES, seen)))
    assert len(replies) == 1
    assert seen == []


def test_no_explainer_yields_once(monkeypatch: pytest.MonkeyPatch) -> None:
    _solve(monkeypatch)
    replies = list(answer_stream(EQUATION, LEXICON, DB_PATH))
    assert replies == [answer(EQUATION, LEXICON, DB_PATH)]


def test_failure_mid_stream_drops_the_words(monkeypatch: pytest.MonkeyPatch) -> None:
    _solve(monkeypatch)
    pieces: list[object] = ["Made ", "up ", RuntimeError("made up model failure")]
    replies = list(answer_stream(EQUATION, LEXICON, DB_PATH, _streamer(pieces, [])))
    plain = answer(EQUATION, LEXICON, DB_PATH)
    assert replies[0] == plain
    assert EXPLAINER_HEADING in replies[1].text
    assert replies[-1] == plain


def test_failure_before_any_words_yields_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _solve(monkeypatch)
    pieces: list[object] = [RuntimeError("made up model failure")]
    replies = list(answer_stream(EQUATION, LEXICON, DB_PATH, _streamer(pieces, [])))
    assert replies == [answer(EQUATION, LEXICON, DB_PATH)]


def test_non_string_piece_drops_the_words(monkeypatch: pytest.MonkeyPatch) -> None:
    _solve(monkeypatch)
    pieces: list[object] = ["Made up ", 42]
    replies = list(answer_stream(EQUATION, LEXICON, DB_PATH, _streamer(pieces, [])))
    assert replies[-1] == answer(EQUATION, LEXICON, DB_PATH)


@pytest.mark.parametrize("pieces", [[], ["", "  ", "\n"]])
def test_empty_or_blank_pieces_add_nothing(
    monkeypatch: pytest.MonkeyPatch, pieces: list[object]
) -> None:
    _solve(monkeypatch)
    replies = list(answer_stream(EQUATION, LEXICON, DB_PATH, _streamer(pieces, [])))
    assert replies == [answer(EQUATION, LEXICON, DB_PATH)]


def test_plain_list_works_as_streaming_explainer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Any iterable of strings will do, not only a generator.
    _solve(monkeypatch)
    replies = list(answer_stream(EQUATION, LEXICON, DB_PATH, lambda m: list(PIECES)))
    assert replies[-1].text.endswith(f"{EXPLAINER_HEADING}\nMade up words.")
