"""Tests for the app server, run as a real server on a free port.

Every question and reply text here is made up. No model, no database.
"""

import http.client
import json
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from offline_tutor.app.profile import ProfileStore
from offline_tutor.app.server import (
    BADGES,
    HOST,
    LESSON_PENDING_MESSAGE,
    AppServer,
    reply_fields,
)
from offline_tutor.chunk import Chunk
from offline_tutor.lesson_db import create_db, insert_chunks
from offline_tutor.router import REFUSAL_MESSAGE, Lexicon, build_lexicon
from offline_tutor.tutor import NOT_FOUND_MESSAGE, TutorReply, answer

# No proxy, even if the machine has one configured.
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))

EMPTY_LEXICON = Lexicon(frozenset(), frozenset())


class Running:
    def __init__(self, server: AppServer) -> None:
        self.server = server
        self.thread = threading.Thread(target=server.run, daemon=True)
        self.thread.start()

    def url(self, path: str) -> str:
        return self.server.url + path.lstrip("/")

    def get(self, path: str) -> tuple[int, Any, dict[str, str]]:
        return self._open(urllib.request.Request(self.url(path)))

    def post(
        self,
        path: str,
        body: object = None,
        content_type: str = "application/json",
    ) -> tuple[int, Any, dict[str, str]]:
        data = json.dumps(body if body is not None else {}).encode()
        request = urllib.request.Request(
            self.url(path),
            data=data,
            method="POST",
            headers={"Content-Type": content_type},
        )
        return self._open(request)

    def _open(self, request: urllib.request.Request) -> tuple[int, Any, dict[str, str]]:
        try:
            with OPENER.open(request, timeout=5) as response:
                raw = response.read()
                status = response.status
                headers = dict(response.headers)
        except urllib.error.HTTPError as e:
            raw, status, headers = e.read(), e.code, dict(e.headers)
        if headers.get("Content-Type", "").startswith("application/json"):
            return status, json.loads(raw), headers
        return status, raw.decode("utf-8"), headers

    def stop(self) -> None:
        self.server.stop_soon()
        self.thread.join(timeout=5)


def _static(tmp_path: Path) -> Path:
    static = tmp_path / "static"
    static.mkdir()
    (static / "index.html").write_text("<p>made up page</p>", encoding="utf-8")
    (static / "app.css").write_text("p { color: black; }", encoding="utf-8")
    (tmp_path / "secret.html").write_text("outside", encoding="utf-8")
    return static


def _fake_ask(seen: list[str]):
    def ask(question: str) -> TutorReply:
        seen.append(question)
        return TutorReply("solved", "Made up steps.", "made_up_reason", "1x = 1")

    return ask


@pytest.fixture
def seen() -> list[str]:
    return []


@pytest.fixture
def app(tmp_path: Path, seen: list[str]) -> Iterator[Running]:
    running = Running(
        AppServer(
            _fake_ask(seen),
            static_dir=_static(tmp_path),
            examples=("made up example one", "made up example two"),
        )
    )
    yield running
    running.stop()


def test_binds_to_loopback_only(app: Running) -> None:
    assert HOST == "127.0.0.1"
    assert app.server.server_address[0] == "127.0.0.1"
    assert app.server.port > 0


def test_ping(app: Running) -> None:
    assert app.get("/api/ping")[:2] == (200, {"ok": True})


def test_index_and_css_served_with_offline_headers(app: Running) -> None:
    status, body, headers = app.get("/")
    assert status == 200
    assert body == "<p>made up page</p>"
    assert headers["Content-Type"].startswith("text/html")
    assert "default-src 'self'" in headers["Content-Security-Policy"]
    status, body, headers = app.get("/app.css")
    assert status == 200
    assert headers["Content-Type"].startswith("text/css")


@pytest.mark.parametrize(
    "path", ["/missing.html", "/../secret.html", "/%2e%2e/secret.html", "/x.py"]
)
def test_unknown_or_outside_files_are_not_found(app: Running, path: str) -> None:
    assert app.get(path)[0] == 404


def test_unknown_api_route(app: Running) -> None:
    assert app.get("/api/nothing")[0] == 404
    assert app.get("/api/ask")[0] == 404  # ask is POST only


def test_config_lists_examples_and_modes(app: Running) -> None:
    status, body, _ = app.get("/api/config")
    assert status == 200
    assert body["examples"] == ["made up example one", "made up example two"]
    assert body["live_modes"] == ["auto", "solve"]
    assert body["coming_soon_modes"] == ["study_plan", "explain"]


def test_guest(app: Running) -> None:
    assert app.post("/api/guest")[:2] == (200, {"name": "Guest", "guest": True})


@pytest.mark.parametrize("mode", ["auto", "solve"])
def test_ask_returns_reply_fields(app: Running, seen: list[str], mode: str) -> None:
    status, body, _ = app.post("/api/ask", {"question": "  1x = 1 ", "mode": mode})
    assert status == 200
    assert body == {
        "kind": "solved",
        "badge": "Solved",
        "text": "Made up steps.",
        "route_reason": "made_up_reason",
        "interpreted": "1x = 1",
        "title": "Solving: 1x = 1",
        "steps": [
            {
                "label": "The equation already has x alone on the left side.",
                "math": None,
            }
        ],
        "answer": "x = 1",
        "check": "put x = 1 into 1x = 1. Left side: 1. Right side: 1. "
        "Both sides are equal.",
        "mode": mode,
    }
    assert seen == ["1x = 1"]


def _solved_by_tutor(question: str) -> dict[str, Any]:
    def ask(q: str) -> TutorReply:
        return answer(q, EMPTY_LEXICON, Path("unused.db"))

    reply = ask(question)
    assert reply.kind == "solved"
    return reply_fields(reply, question)


def test_solved_reply_has_numbered_steps_answer_and_check() -> None:
    fields = _solved_by_tutor("4x + 2 = 18")
    assert fields["title"] == "Solving: 4x + 2 = 18"
    assert fields["steps"] == [
        {
            "label": "Subtract 2 from both sides to move the constants to the right",
            "math": "4x = 16",
        },
        {"label": "Divide both sides by 4", "math": "x = 4"},
    ]
    assert fields["answer"] == "x = 4"
    assert fields["check"].startswith("put x = 4 into 4x + 2 = 18.")
    assert "Left side: 18. Right side: 18." in fields["check"]
    # The plain text field stays, so older screens keep working.
    assert "Answer: x = 4." in fields["text"]


def test_solved_fields_come_from_the_solution_not_the_text() -> None:
    reply = TutorReply("solved", "made up text with no steps", "made_up", "4x + 2 = 18")
    fields = reply_fields(reply, "4x + 2 = 18")
    assert fields["answer"] == "x = 4"
    assert fields["text"] == "made up text with no steps"


@pytest.mark.parametrize(
    ("question", "answer_text"),
    [
        ("3x + 1 = 3x + 2", "No solution"),
        ("2x + 2 = 2(x + 1)", "Every number is a solution"),
        ("7 = 2t", "t = 7/2, which is 3.5 as a decimal"),
    ],
)
def test_solved_outcomes(question: str, answer_text: str) -> None:
    fields = _solved_by_tutor(question)
    assert fields["answer"] == answer_text
    assert fields["check"]
    labels = [s["label"] for s in fields["steps"]]
    assert all(not label.startswith(("Answer", "Check")) for label in labels)


def test_solved_card_is_empty_if_the_engine_disagrees() -> None:
    # An interpretation that does not match keeps the plain text only.
    reply = TutorReply("solved", "made up steps", "made_up", "9z = 9")
    fields = reply_fields(reply, "4x + 2 = 18")
    assert (fields["title"], fields["steps"]) == (None, [])
    assert (fields["answer"], fields["check"]) == (None, None)


def test_other_replies_have_an_empty_card() -> None:
    fields = reply_fields(TutorReply("refusal", REFUSAL_MESSAGE, "made_up", None))
    assert (fields["title"], fields["steps"]) == (None, [])
    assert (fields["answer"], fields["check"]) == (None, None)


@pytest.mark.parametrize(
    "question",
    ["made up question about weekend weather", "explain made up words", "solve 2y + 1"],
)
def test_solve_without_an_equation_gives_a_hint(
    app: Running, seen: list[str], question: str
) -> None:
    status, body, _ = app.post("/api/ask", {"question": question, "mode": "solve"})
    assert status == 200
    assert body["kind"] == "hint"
    assert body["text"] == "Type an equation, for example 3x - 5 = 10"
    assert body["mode"] == "solve"
    assert seen == []


def test_auto_without_an_equation_still_asks_the_tutor(
    app: Running, seen: list[str]
) -> None:
    question = "made up question about weekend weather"
    app.post("/api/ask", {"question": question, "mode": "auto"})
    assert seen == [question]


def test_solve_with_an_equation_asks_the_tutor(app: Running, seen: list[str]) -> None:
    app.post("/api/ask", {"question": "please solve 1x = 1", "mode": "solve"})
    assert seen == ["please solve 1x = 1"]


def test_ask_mode_defaults_to_auto(app: Running) -> None:
    assert app.post("/api/ask", {"question": "1x = 1"})[1]["mode"] == "auto"


@pytest.mark.parametrize("question", ["", "   ", "\t\n"])
def test_empty_question_does_not_reach_the_tutor(
    app: Running, seen: list[str], question: str
) -> None:
    status, body, _ = app.post("/api/ask", {"question": question, "mode": "auto"})
    assert status == 200
    assert body["kind"] == "empty"
    assert seen == []


@pytest.mark.parametrize("mode", ["explain", "study_plan", "made_up_mode"])
def test_modes_that_are_not_live_are_rejected(
    app: Running, seen: list[str], mode: str
) -> None:
    status, body, _ = app.post("/api/ask", {"question": "1x = 1", "mode": mode})
    assert status == 400
    assert "error" in body
    assert seen == []


@pytest.mark.parametrize("body", [{"question": 5}, {"question": "1x = 1", "mode": 1}])
def test_ask_rejects_non_text(app: Running, body: dict[str, object]) -> None:
    assert app.post("/api/ask", body)[0] == 400


def test_ask_rejects_bad_json(app: Running) -> None:
    request = urllib.request.Request(
        app.url("/api/ask"),
        data=b"not json",
        method="POST",
        headers={"Content-Type": "application/json"},
    )
    assert app._open(request)[0] == 400


def test_post_must_be_json(app: Running, seen: list[str]) -> None:
    status, _, _ = app.post(
        "/api/ask", {"question": "1x = 1"}, content_type="text/plain"
    )
    assert status == 415
    assert seen == []


def test_other_host_names_are_refused(app: Running) -> None:
    conn = http.client.HTTPConnection(HOST, app.server.port, timeout=5)
    try:
        conn.request("GET", "/api/ping", headers={"Host": "made-up.example:80"})
        assert conn.getresponse().status == 403
    finally:
        conn.close()


def test_every_reply_kind_has_a_badge() -> None:
    assert set(BADGES) == {"solved", "lesson", "refusal", "unreadable"}
    assert BADGES["refusal"] == REFUSAL_MESSAGE


def test_ask_through_the_real_tutor(tmp_path: Path) -> None:
    # Equations and refusals never open the database, so a missing path is fine.
    def ask(question: str) -> TutorReply:
        return answer(question, EMPTY_LEXICON, tmp_path / "unused.db")

    running = Running(AppServer(ask, static_dir=_static(tmp_path)))
    try:
        _, solved, _ = running.post("/api/ask", {"question": "4x + 2 = 18"})
        assert solved["kind"] == "solved"
        assert solved["badge"] == "Solved"
        assert solved["interpreted"] is not None
        assert "x = 4" in solved["text"]
        _, refused, _ = running.post(
            "/api/ask", {"question": "made up question about weekend weather"}
        )
        assert refused["kind"] == "refusal"
        assert refused["badge"] == REFUSAL_MESSAGE
        assert refused["text"] == REFUSAL_MESSAGE
    finally:
        running.stop()


# Made-up lesson chunks: the bodies must never reach the browser.
LESSON_BODIES = (
    "Made up body one: keep both sides of a linear equation balanced.",
    "Made up body two: do the same thing to both sides of a linear equation.",
)
LESSON_CHUNKS = [
    Chunk(
        "9.1",
        "Made up linear equations",
        "9.1.1 Made up linear equations",
        "explanation",
        1,
        1,
        "9.1.1 Made up linear equations\n" + LESSON_BODIES[0],
    ),
    Chunk(
        "9.1",
        "Made up linear equations",
        "9.1.2 Made up balancing",
        "explanation",
        2,
        2,
        "9.1.2 Made up balancing\n" + LESSON_BODIES[1],
    ),
]


def test_lesson_reply_never_sends_lesson_text(tmp_path: Path) -> None:
    db_path = tmp_path / "lessons.db"
    conn = create_db(db_path)
    insert_chunks(conn, LESSON_CHUNKS)
    conn.close()
    lexicon = build_lexicon(db_path)

    def ask(question: str) -> TutorReply:
        return answer(question, lexicon, db_path)

    question = "explain linear equations"
    # The tutor itself returns the chunk bodies; the server must drop them.
    assert all(body in ask(question).text for body in LESSON_BODIES)
    running = Running(AppServer(ask, static_dir=_static(tmp_path)))
    try:
        for mode in ("auto", "solve"):
            status, reply, _ = running.post(
                "/api/ask", {"question": question, "mode": mode}
            )
            assert status == 200
            raw = json.dumps(reply)
            for body in (*LESSON_BODIES, "balanced", "same thing"):
                assert body not in raw
            if mode == "auto":
                assert reply["kind"] == "lesson"
                assert reply["badge"] == "Lesson"
                assert reply["title"] == "9.1.1 Made up linear equations"
                assert reply["text"] == (
                    f"9.1.1 Made up linear equations\n{LESSON_PENDING_MESSAGE}"
                )
    finally:
        running.stop()


def test_lesson_fields_keep_only_the_heading() -> None:
    reply = TutorReply(
        "lesson", "9.9 Made up heading\nmade up body\n\n9.9.1 Next\nmore", "x", None
    )
    fields = reply_fields(reply)
    assert fields["title"] == "9.9 Made up heading"
    assert fields["text"] == f"9.9 Made up heading\n{LESSON_PENDING_MESSAGE}"
    assert "body" not in json.dumps(fields)
    assert (fields["steps"], fields["answer"], fields["check"]) == ([], None, None)


def test_lesson_with_nothing_found() -> None:
    fields = reply_fields(TutorReply("lesson", NOT_FOUND_MESSAGE, "x", None))
    assert fields["title"] is None
    assert fields["text"] == NOT_FOUND_MESSAGE


def test_quit_stops_the_server(app: Running) -> None:
    assert app.post("/api/quit")[:2] == (200, {"ok": True})
    app.thread.join(timeout=5)
    assert not app.thread.is_alive()


def test_stops_when_no_ping_arrives(tmp_path: Path) -> None:
    server = AppServer(
        _fake_ask([]),
        static_dir=_static(tmp_path),
        idle_timeout=0.5,
        startup_grace=0.0,
    )
    running = Running(server)
    running.thread.join(timeout=5)
    assert not running.thread.is_alive()


def test_pings_keep_the_server_alive(tmp_path: Path) -> None:
    server = AppServer(
        _fake_ask([]),
        static_dir=_static(tmp_path),
        idle_timeout=0.8,
        startup_grace=0.0,
    )
    running = Running(server)
    try:
        end = time.monotonic() + 2.0
        while time.monotonic() < end:
            assert running.get("/api/ping")[0] == 200
            time.sleep(0.2)
        assert running.thread.is_alive()
        running.thread.join(timeout=5)  # pings stop, so the server stops
        assert not running.thread.is_alive()
    finally:
        running.stop()


@pytest.fixture
def with_profiles(tmp_path: Path, seen: list[str]) -> Iterator[Running]:
    store = ProfileStore(tmp_path / "profiles.json", iterations=1_000)
    running = Running(
        AppServer(_fake_ask(seen), static_dir=_static(tmp_path), profiles=store)
    )
    yield running
    running.stop()


def test_profiles_create_list_and_sign_in(with_profiles: Running) -> None:
    app = with_profiles
    assert app.get("/api/profiles")[:2] == (200, {"profiles": []})
    status, plain, _ = app.post("/api/profiles", {"name": "Made Up Plain"})
    assert status == 200
    assert plain["name"] == "Made Up Plain"
    assert plain["has_pin"] is False
    _, locked, _ = app.post("/api/profiles", {"name": "Made Up Lock", "pin": "2468"})
    assert locked["has_pin"] is True
    assert app.get("/api/profiles")[1] == {"profiles": [plain, locked]}
    assert app.post("/api/signin", {"id": plain["id"]})[:2] == (200, plain)
    assert app.post("/api/signin", {"id": locked["id"], "pin": "2468"})[:2] == (
        200,
        locked,
    )


def test_sign_in_with_wrong_pin_is_refused(with_profiles: Running) -> None:
    app = with_profiles
    _, locked, _ = app.post("/api/profiles", {"name": "Made Up Lock", "pin": "2468"})
    status, body, _ = app.post("/api/signin", {"id": locked["id"], "pin": "8642"})
    assert status == 401
    assert "error" in body
    assert app.post("/api/signin", {"id": locked["id"]})[0] == 401
    assert app.post("/api/signin", {"id": "made-up-id"})[0] == 401


@pytest.mark.parametrize(
    "body", [{"name": ""}, {"name": "Made Up", "pin": "12"}, {"name": 3}]
)
def test_bad_new_profile_is_refused(
    with_profiles: Running, body: dict[str, object]
) -> None:
    status, reply, _ = with_profiles.post("/api/profiles", body)
    assert status == 400
    assert "error" in reply


def test_profiles_off_without_a_store(app: Running) -> None:
    assert app.get("/api/profiles")[0] == 404


def test_profile_file_holds_no_questions_or_replies(
    tmp_path: Path, with_profiles: Running
) -> None:
    app = with_profiles
    app.post("/api/profiles", {"name": "Made Up Asker", "pin": "1357"})
    _, reply, _ = app.post("/api/ask", {"question": "made up question 77"})
    raw = (tmp_path / "profiles.json").read_text(encoding="utf-8")
    assert reply["text"] == "Made up steps."
    assert "Made up steps." not in raw
    assert "made up question 77" not in raw
    assert "1357" not in raw


def test_every_post_must_be_json(app: Running) -> None:
    # Even routes that ignore the body, so another web page cannot call them.
    assert app.post("/api/quit", content_type="text/plain")[0] == 415
    assert app.post("/api/guest", content_type="text/plain")[0] == 415
    assert app.thread.is_alive()


def test_tutor_error_becomes_a_json_error(tmp_path: Path) -> None:
    def broken(question: str) -> TutorReply:
        raise RuntimeError("made up failure")

    running = Running(AppServer(broken, static_dir=_static(tmp_path)))
    try:
        status, body, _ = running.post("/api/ask", {"question": "1x = 1"})
        assert status == 500
        assert "made up failure" not in body["error"]
    finally:
        running.stop()
