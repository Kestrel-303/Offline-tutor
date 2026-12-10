"""Tests for trimming the lesson route (no model, no database).

Routing and retrieval are replaced by fakes; every chunk text is made up.
"""

from pathlib import Path

import pytest

import offline_tutor.tutor as tutor
from offline_tutor.lesson_db import SearchResult
from offline_tutor.router import REFUSAL_MESSAGE, Lexicon, RouteDecision
from offline_tutor.tutor import Explainer, answer, answer_stream

LEXICON = Lexicon(frozenset(), frozenset())
DB_PATH = Path("unused.db")
DOTS = "..."
ESTIMATE = tutor.estimate_tokens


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


def test_explainer_sees_only_shown_chunks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    long_text = "Made up words go here. " * WORD_REPEATS
    results = [_result(1, "S1", long_text), _result(2, "S2", "Hidden made up.")]
    _fake_lesson(monkeypatch, results)
    seen: list[str] = []

    def explainer(messages: list[dict[str, str]]) -> str:
        seen.append(messages[-1]["content"])
        return "Made up words."

    answer("made up question", LEXICON, DB_PATH, explainer)
    assert len(seen) == 1
    assert "Hidden made up." not in seen[0]
    # The whole chunk fits the budget, so it is sent uncut.
    assert long_text.strip() in seen[0]


def test_whitespace_is_collapsed(monkeypatch: pytest.MonkeyPatch) -> None:
    # Inside a paragraph, spaces, tabs and single line breaks become one space.
    results = [_result(1, "S1", "  Made \t up\r\n  note  with\ngaps.  ")]
    _fake_lesson(monkeypatch, results)
    text = answer("made up question", LEXICON, DB_PATH).text
    assert text == "Made up heading 1\nMade up note with gaps."


def test_paragraph_breaks_are_kept(monkeypatch: pytest.MonkeyPatch) -> None:
    body = "First made  up\npara.\n\nSecond made up para.\n \n\n\nThird \t one."
    results = [_headed(1, "S1", body)]
    _fake_lesson(monkeypatch, results)
    text = answer("made up question", LEXICON, DB_PATH).text
    assert text == (
        "Made up heading 1\nFirst made up para.\n\nSecond made up para.\n\nThird one."
    )


def test_paragraph_breaks_kept_when_heading_on_same_line(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    results = [_result(1, "S1", "Made up heading 1 First para.\n\nSecond para.")]
    _fake_lesson(monkeypatch, results)
    text = answer("made up question", LEXICON, DB_PATH).text
    assert text == "Made up heading 1\nFirst para.\n\nSecond para."


def test_explainer_copy_keeps_paragraph_breaks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    results = [_headed(1, "S1", "One made up.\n\nTwo made up.")]
    _fake_lesson(monkeypatch, results)
    seen: list[list[dict[str, str]]] = []
    answer("made up question", LEXICON, DB_PATH, _capture(seen))
    assert "Made up heading 1\nOne made up.\n\nTwo made up." in seen[0][-1]["content"]


def test_strip_heading_keeps_body_line_breaks() -> None:
    text = "Made up\theading 1  First.\n\nSecond."
    assert tutor._strip_heading(text, "Made up heading 1") == "First.\n\nSecond."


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


def test_body_of_old_cap_length_is_shown_whole(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    body = "w" * 600
    results = [_headed(1, "S1", body)]
    _fake_lesson(monkeypatch, results)
    text = answer("made up question", LEXICON, DB_PATH).text
    assert text == "Made up heading 1\n" + body
    assert DOTS not in text


def test_long_body_is_shown_whole(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    body = "z" * 1450
    results = [_headed(1, "S1", body)]
    _fake_lesson(monkeypatch, results)
    text = answer("made up question", LEXICON, DB_PATH).text
    assert text == "Made up heading 1\n" + body


# Paragraph size follows the budget, so four paragraphs fit and eight do not
# (about 115 characters each at a 500-token budget and 2 characters a token).
WORD_REPEATS = tutor.PROMPT_TOKEN_BUDGET * tutor.CHARS_PER_TOKEN // 140


def _long_body(chunk_id: int, n_paras: int) -> str:
    """Made-up paragraphs sized from the budget, split by blank lines."""
    return "\n\n".join(
        f"Para {chunk_id}-{i} "
        + "made up words " * WORD_REPEATS
        + f"end {chunk_id}-{i}."
        for i in range(n_paras)
    )


def _para(chunk_id: int, i: int) -> str:
    return " ".join(_long_body(chunk_id, i + 1).split("\n\n")[i].split())


def _capture(seen: list[list[dict[str, str]]]) -> Explainer:
    def explainer(messages: list[dict[str, str]]) -> str:
        seen.append(messages)
        return "Made up words."

    return explainer


def test_shown_text_is_never_cut(monkeypatch: pytest.MonkeyPatch) -> None:
    results = [_headed(7, "S1", _long_body(7, 4)), _headed(3, "S1", _long_body(3, 4))]
    _fake_lesson(monkeypatch, results)
    text = answer("made up question", LEXICON, DB_PATH, _capture([])).text
    notes = text.split("\n\n" + tutor.EXPLAINER_HEADING)[0]
    assert not notes.endswith(DOTS)
    assert notes.endswith("end 3-3.")
    for chunk_id in (7, 3):
        for i in range(4):
            assert _para(chunk_id, i) in notes


def test_explainer_text_fits_budget_and_cuts_at_paragraphs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Two chunks of four budget-sized paragraphs are over the budget.
    results = [_headed(7, "S1", _long_body(7, 4)), _headed(3, "S1", _long_body(3, 4))]
    _fake_lesson(monkeypatch, results)
    seen: list[list[dict[str, str]]] = []
    answer("made up question", LEXICON, DB_PATH, _capture(seen))
    assert len(seen) == 1
    messages = seen[0]
    assert tutor._prompt_tokens(messages, ESTIMATE) <= tutor.PROMPT_TOKEN_BUDGET
    total_chars = sum(len(m["content"]) for m in messages)
    assert total_chars <= tutor.PROMPT_TOKEN_BUDGET * tutor.CHARS_PER_TOKEN
    user = messages[-1]["content"]
    paras = [(c, i) for c in (7, 3) for i in range(4)]
    sent = [_para(c, i) in user for c, i in paras]
    # Something was cut, the top chunk is whole, and what was sent is a
    # prefix of whole paragraphs in rank order.
    assert not all(sent)
    assert all(sent[:4])
    assert sent == sorted(sent, reverse=True)
    for c, i in paras:
        assert (f"Para {c}-{i} " in user) == (f"end {c}-{i}." in user)
    assert not user.endswith(DOTS)


def test_explainer_keeps_rank_order(monkeypatch: pytest.MonkeyPatch) -> None:
    results = [_headed(7, "S1", "First ranked made up."), _headed(3, "S1", "Second.")]
    _fake_lesson(monkeypatch, results)
    seen: list[list[dict[str, str]]] = []
    answer("made up question", LEXICON, DB_PATH, _capture(seen))
    user = seen[0][-1]["content"]
    assert user.index("Made up heading 7") < user.index("Made up heading 3")
    assert user.index("First ranked made up.") < user.index("Second.")


def test_long_question_leaves_less_room_for_notes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    results = [_headed(7, "S1", _long_body(7, 4)), _headed(3, "S1", _long_body(3, 4))]
    _fake_lesson(monkeypatch, results)
    short: list[list[dict[str, str]]] = []
    long: list[list[dict[str, str]]] = []
    answer("made up question", LEXICON, DB_PATH, _capture(short))
    long_question = "made up question " * WORD_REPEATS
    answer(long_question, LEXICON, DB_PATH, _capture(long))
    assert tutor._prompt_tokens(long[0], ESTIMATE) <= tutor.PROMPT_TOKEN_BUDGET
    short_paras = sum(
        _para(c, i) in short[0][-1]["content"] for c in (7, 3) for i in range(4)
    )
    long_paras = sum(
        _para(c, i) in long[0][-1]["content"] for c in (7, 3) for i in range(4)
    )
    assert long_paras < short_paras


def test_explainer_skipped_when_top_paragraph_cannot_fit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    huge = "made up " * 2000  # one paragraph far over the budget
    results = [_headed(1, "S1", huge)]
    _fake_lesson(monkeypatch, results)

    def explainer(messages: list[dict[str, str]]) -> str:
        raise AssertionError("explainer must not get an over-budget prompt")

    reply = answer("made up question", LEXICON, DB_PATH, explainer)
    assert reply.kind == "lesson"
    assert reply.text == "Made up heading 1\n" + " ".join(huge.split())


def test_explainer_gets_whole_notes_when_they_fit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    results = [
        _headed(1, "S1", "One made up.\n\nTwo made up."),
        _headed(2, "S1", "Three."),
    ]
    _fake_lesson(monkeypatch, results)
    seen: list[list[dict[str, str]]] = []
    reply = answer("made up question", LEXICON, DB_PATH, _capture(seen))
    shown = reply.text.split("\n\n" + tutor.EXPLAINER_HEADING)[0]
    assert shown in seen[0][-1]["content"]


def test_paragraphs_split_at_blank_lines() -> None:
    text = "One  made\nup.\n \n\nTwo made up.\n\n\n"
    assert tutor._paragraphs(text) == ["One made up.", "Two made up."]


def test_prompt_budget_and_answer_fit_in_context() -> None:
    assert tutor.PROMPT_TOKEN_BUDGET > 0
    assert tutor.ANSWER_TOKENS > 0
    assert tutor.PROMPT_TOKEN_BUDGET + tutor.ANSWER_TOKENS <= tutor.N_CTX


@pytest.mark.parametrize(
    ("text", "tokens"), [("", 0), ("a", 1), ("ab", 1), ("abc", 2), ("x" * 10, 5)]
)
def test_default_counter_is_two_characters_a_token(text: str, tokens: int) -> None:
    assert tutor.CHARS_PER_TOKEN == 2
    assert tutor.estimate_tokens(text) == tokens


def test_prompt_tokens_adds_overhead_per_message() -> None:
    messages = [{"role": "system", "content": "abcd"}, {"role": "user", "content": ""}]
    expected = 4 + 0 + 2 * tutor.MESSAGE_OVERHEAD_TOKENS
    assert tutor._prompt_tokens(messages, len) == expected


def _two_long_chunks(monkeypatch: pytest.MonkeyPatch) -> None:
    results = [_headed(7, "S1", _long_body(7, 4)), _headed(3, "S1", _long_body(3, 4))]
    _fake_lesson(monkeypatch, results)


def _sent_paras(user: str) -> int:
    return sum(_para(c, i) in user for c in (7, 3) for i in range(4))


def test_fake_counter_is_used_for_fitting(monkeypatch: pytest.MonkeyPatch) -> None:
    _two_long_chunks(monkeypatch)
    counted: list[str] = []

    def free(text: str) -> int:
        counted.append(text)
        return 0

    seen: list[list[dict[str, str]]] = []
    answer("made up question", LEXICON, DB_PATH, _capture(seen), count_tokens=free)
    assert counted
    # Nothing costs anything, so all eight paragraphs are sent.
    assert _sent_paras(seen[0][-1]["content"]) == 8


def test_cheaper_counter_sends_more_than_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _two_long_chunks(monkeypatch)
    default: list[list[dict[str, str]]] = []
    cheaper: list[list[dict[str, str]]] = []

    def four_chars(text: str) -> int:
        return -(-len(text) // 4)

    answer("made up question", LEXICON, DB_PATH, _capture(default))
    answer(
        "made up question", LEXICON, DB_PATH, _capture(cheaper), count_tokens=four_chars
    )
    assert tutor._prompt_tokens(cheaper[0], four_chars) <= tutor.PROMPT_TOKEN_BUDGET
    default_sent = _sent_paras(default[0][-1]["content"])
    assert _sent_paras(cheaper[0][-1]["content"]) > default_sent


def test_one_paragraph_over_budget_skips_explainer_at_estimate(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # A single paragraph a little over the budget (at 2 characters a token)
    # gets no explanation, though its chunk is still shown whole.
    over = tutor.PROMPT_TOKEN_BUDGET * tutor.CHARS_PER_TOKEN
    body = ("made up " * over)[:over].strip()
    _fake_lesson(monkeypatch, [_headed(1, "S1", body)])
    seen: list[list[dict[str, str]]] = []
    reply = answer("made up question", LEXICON, DB_PATH, _capture(seen))
    assert seen == []
    assert reply.text == "Made up heading 1\n" + body


def test_costly_counter_skips_explainer(monkeypatch: pytest.MonkeyPatch) -> None:
    _two_long_chunks(monkeypatch)
    seen: list[list[dict[str, str]]] = []

    def costly(text: str) -> int:
        return tutor.PROMPT_TOKEN_BUDGET

    reply = answer(
        "made up question", LEXICON, DB_PATH, _capture(seen), count_tokens=costly
    )
    assert seen == []
    assert reply.text.endswith("end 3-3.")


def test_counter_does_not_change_shown_text(monkeypatch: pytest.MonkeyPatch) -> None:
    _two_long_chunks(monkeypatch)
    plain = answer("made up question", LEXICON, DB_PATH)
    counted = answer("made up question", LEXICON, DB_PATH, count_tokens=len)
    assert plain == counted


def test_stream_uses_the_same_counter(monkeypatch: pytest.MonkeyPatch) -> None:
    _two_long_chunks(monkeypatch)
    seen: list[list[dict[str, str]]] = []

    def streamer(messages: list[dict[str, str]]) -> list[str]:
        seen.append(messages)
        return ["Made up words."]

    def free(text: str) -> int:
        return 0

    stream = answer_stream(
        "made up question", LEXICON, DB_PATH, streamer, count_tokens=free
    )
    list(stream)
    assert _sent_paras(seen[0][-1]["content"]) == 8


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
    assert DOTS not in reply.text


def test_refusal_reply_is_unchanged(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        tutor, "route", lambda q, lex: RouteDecision("refuse", "inequality_sign")
    )
    reply = answer("made up question", LEXICON, DB_PATH)
    assert reply.kind == "refusal"
    assert reply.text == REFUSAL_MESSAGE == "I can't help with that"
    assert reply.interpreted is None
