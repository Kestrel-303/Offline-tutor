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

from offline_tutor.app.server import BADGES, HOST, AppServer
from offline_tutor.router import REFUSAL_MESSAGE, Lexicon
from offline_tutor.tutor import TutorReply, answer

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
        "mode": mode,
    }
    assert seen == ["1x = 1"]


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
