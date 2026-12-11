"""Local app server: static screens plus a small JSON API. Standard library only.

Binds to 127.0.0.1 only and makes no network calls. The screens ping
/api/ping every few seconds; when no request arrives for idle_timeout
seconds (or /api/quit is called) the server stops, so closing the window
ends the program.

API (all JSON):
  GET  /api/ping      heartbeat
  GET  /api/config    example questions and the live modes
  GET  /api/profiles  {"profiles": [{"id", "name", "has_pin"}]}
  POST /api/profiles  {"name", "pin"?} -> the new profile
  POST /api/signin    {"id", "pin"?} -> the profile, or 401
  POST /api/guest     {"name": "Guest", "guest": true}; nothing is saved
  POST /api/ask       {"question", "mode"} -> the TutorReply fields
  POST /api/quit      stop the server

/api/ask returns one whole reply. Its fields are built by reply_fields(), so
a later streaming endpoint can send the same fields (text in pieces) and the
screens keep one way of showing a reply. A solved reply also carries title,
steps, answer and check, taken from the verified Solution (never from a
model). A lesson reply carries only its section title and a fixed line,
never lesson text. Other replies have these fields empty. In Solve mode a
question with no equation gets a hint (kind "hint") without asking the tutor.
"""

import json
import threading
import time
from collections.abc import Callable, Sequence
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from offline_tutor.app.profile import Profile, ProfileError, ProfileStore
from offline_tutor.equations import extract_equations, solve_linear
from offline_tutor.gui_core import EXAMPLES
from offline_tutor.router import REFUSAL_MESSAGE
from offline_tutor.tutor import NOT_FOUND_MESSAGE, ReplyKind, TutorReply

HOST = "127.0.0.1"
STATIC_DIR = Path(__file__).resolve().parent / "static"
IDLE_TIMEOUT = 20.0
# The window may take a while to open on a slow laptop, so the first ping
# gets longer than idle_timeout.
STARTUP_GRACE = 60.0
MAX_BODY_BYTES = 64 * 1024

AskFn = Callable[[str], TutorReply]

LIVE_MODES = ("auto", "solve")
COMING_SOON_MODES = ("study_plan", "explain")

# The small badge the chat shows for each reply kind. A refusal shows the
# tutor's own refusal wording.
BADGES: dict[ReplyKind, str] = {
    "solved": "Solved",
    "lesson": "Lesson",
    "refusal": REFUSAL_MESSAGE,
    "unreadable": "Could not read",
}
EMPTY_MESSAGE = "Please type a question about linear equations, then press Send."
SOLVE_HINT = "Type an equation, for example 3x - 5 = 10"
# Shown under the section title until the model explanation is wired.
LESSON_PENDING_MESSAGE = "A written explanation will appear here soon."

CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
}
# Only this computer's own pages may load: no outside scripts, styles,
# fonts, images or connections.
SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; connect-src 'self'; img-src 'self'; "
        "object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Cache-Control": "no-store",
    "Referrer-Policy": "no-referrer",
}


class ApiError(Exception):
    def __init__(self, status: HTTPStatus, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message


def _no_card() -> dict[str, Any]:
    return {"title": None, "steps": [], "answer": None, "check": None}


def _notice(kind: str, badge: str, text: str, mode: str) -> dict[str, Any]:
    """A reply made by the server itself, without asking the tutor."""
    return {
        "kind": kind,
        "badge": badge,
        "text": text,
        "route_reason": "",
        "interpreted": None,
        **_no_card(),
        "mode": mode,
    }


def _step_fields(step: str) -> dict[str, str | None]:
    """A step as its plain-language label and the equation it leads to."""
    label, sep, math = step.partition(": ")
    if not sep:
        return {"label": step, "math": None}
    return {"label": label, "math": math.removesuffix(".")}


def solution_fields(question: str, interpreted: str | None) -> dict[str, Any] | None:
    """Title, numbered steps, answer and check for a solved reply; None if unusable.

    TutorReply carries only text, so the equation engine is run again on the
    same question (it is deterministic) and its verified steps are used as
    they are. The check line is the engine's own substitution check. Returns
    None if the result does not match the reply that was shown.
    """
    try:
        solution = solve_linear(question)
    except Exception:
        return None
    if solution.interpreted != interpreted:
        return None
    answers = [s for s in solution.steps if s.startswith("Answer: ")]
    checks = [s for s in solution.steps if s.startswith("Check: ")]
    if len(checks) != 1:
        return None
    if solution.outcome == "unique":
        if len(answers) != 1:
            return None
        answer = answers[0].removeprefix("Answer: ").removesuffix(".")
    elif solution.outcome == "no_solution":
        answer = "No solution"
    else:
        answer = "Every number is a solution"
    steps = [s for s in solution.steps if s not in answers and s not in checks]
    return {
        "title": f"Solving: {solution.interpreted}",
        "steps": [_step_fields(s) for s in steps],
        "answer": answer,
        "check": checks[0].removeprefix("Check: "),
    }


def lesson_title(reply: TutorReply) -> str | None:
    """The heading of the top lesson chunk, or None if nothing was found.

    The tutor writes each chunk as its heading line, then its body, so the
    first line of the reply is the heading. Nothing after it is used.
    """
    if reply.text == NOT_FOUND_MESSAGE:
        return None
    return reply.text.split("\n", 1)[0].strip() or None


def reply_fields(reply: TutorReply, question: str = "") -> dict[str, Any]:
    """The TutorReply parts as separate JSON fields, plus the badge and card.

    A lesson reply never carries lesson text to the browser: only the
    section heading and a fixed line (textbook licensing is unresolved).
    """
    card = _no_card()
    text = reply.text
    if reply.kind == "solved":
        card = solution_fields(question, reply.interpreted) or card
    elif reply.kind == "lesson":
        card["title"] = lesson_title(reply)
        text = NOT_FOUND_MESSAGE
        if card["title"] is not None:
            text = f"{card['title']}\n{LESSON_PENDING_MESSAGE}"
    return {
        "kind": reply.kind,
        "badge": BADGES[reply.kind],
        "text": text,
        "route_reason": reply.route_reason,
        "interpreted": reply.interpreted,
        **card,
    }


class AppServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(
        self,
        ask: AskFn,
        *,
        static_dir: Path = STATIC_DIR,
        profiles: ProfileStore | None = None,
        examples: Sequence[str] = EXAMPLES,
        port: int = 0,
        idle_timeout: float = IDLE_TIMEOUT,
        startup_grace: float = STARTUP_GRACE,
    ) -> None:
        super().__init__((HOST, port), Handler)
        self.ask = ask
        self.profiles = profiles
        self.static_dir = static_dir.resolve()
        self.examples = tuple(examples)
        self.idle_timeout = idle_timeout
        self._deadline = time.monotonic() + max(idle_timeout, startup_grace)
        self._lock = threading.Lock()
        self._stopping = threading.Event()

    @property
    def port(self) -> int:
        return self.server_address[1]

    @property
    def url(self) -> str:
        return f"http://{HOST}:{self.port}/"

    def touch(self) -> None:
        """Any request counts as a sign the window is still open."""
        with self._lock:
            self._deadline = time.monotonic() + self.idle_timeout

    def stop_soon(self) -> None:
        """Stop from any thread, including a request handler."""
        if not self._stopping.is_set():
            self._stopping.set()
            threading.Thread(target=self.shutdown, daemon=True).start()

    def _watch(self) -> None:
        step = min(1.0, self.idle_timeout / 4)
        while not self._stopping.wait(step):
            with self._lock:
                expired = time.monotonic() > self._deadline
            if expired:
                self.stop_soon()

    def run(self) -> None:
        """Serve until the window closes (no pings) or /api/quit."""
        threading.Thread(target=self._watch, daemon=True).start()
        try:
            self.serve_forever(poll_interval=0.2)
        finally:
            self._stopping.set()
            self.server_close()


class Handler(BaseHTTPRequestHandler):
    server_version = "OfflineTutor"
    sys_version = ""

    @property
    def app(self) -> AppServer:
        assert isinstance(self.server, AppServer)
        return self.server

    def log_message(self, format: str, *args: Any) -> None:
        pass  # keep the terminal quiet; questions are never logged

    def do_GET(self) -> None:
        self._handle("GET")

    def do_POST(self) -> None:
        self._handle("POST")

    def _handle(self, method: str) -> None:
        try:
            self._check_host()
            self.app.touch()
            path = self.path.split("?", 1)[0]
            if path.startswith("/api/"):
                self._send_json(HTTPStatus.OK, self._api(method, path))
            elif method == "GET":
                self._send_static(path)
            else:
                raise ApiError(HTTPStatus.METHOD_NOT_ALLOWED, "Method not allowed.")
        except ApiError as e:
            self._send_json(e.status, {"error": e.message})
        except Exception:
            message = "Something went wrong. Please try again."
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": message})

    def _check_host(self) -> None:
        # Refuse requests addressed to any other name (DNS rebinding).
        allowed = {f"{HOST}:{self.app.port}", f"localhost:{self.app.port}"}
        if self.headers.get("Host") not in allowed:
            raise ApiError(HTTPStatus.FORBIDDEN, "Forbidden.")

    def _api(self, method: str, path: str) -> dict[str, Any]:
        routes: dict[tuple[str, str], Callable[[dict[str, Any]], dict[str, Any]]] = {
            ("GET", "/api/ping"): lambda _: {"ok": True},
            ("GET", "/api/config"): self._config,
            ("GET", "/api/profiles"): self._list_profiles,
            ("POST", "/api/profiles"): self._create_profile,
            ("POST", "/api/signin"): self._sign_in,
            ("POST", "/api/guest"): lambda _: {"name": "Guest", "guest": True},
            ("POST", "/api/ask"): self._ask,
            ("POST", "/api/quit"): self._quit,
        }
        handler = routes.get((method, path))
        if handler is None:
            raise ApiError(HTTPStatus.NOT_FOUND, "Not found.")
        # Every POST must be JSON, even one that ignores its body (see _read_json).
        return handler(self._read_json() if method == "POST" else {})

    def _store(self) -> ProfileStore:
        if self.app.profiles is None:
            raise ApiError(HTTPStatus.NOT_FOUND, "Profiles are not available.")
        return self.app.profiles

    @staticmethod
    def _profile_fields(profile: Profile) -> dict[str, Any]:
        return {"id": profile.id, "name": profile.name, "has_pin": profile.has_pin}

    def _list_profiles(self, _: dict[str, Any]) -> dict[str, Any]:
        profiles = self._store().profiles()
        return {"profiles": [self._profile_fields(p) for p in profiles]}

    def _create_profile(self, body: dict[str, Any]) -> dict[str, Any]:
        name, pin = body.get("name"), body.get("pin")
        if not isinstance(name, str) or not isinstance(pin, str | None):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Name and PIN must be text.")
        try:
            return self._profile_fields(self._store().create(name, pin))
        except ProfileError as e:
            raise ApiError(HTTPStatus.BAD_REQUEST, str(e)) from None

    def _sign_in(self, body: dict[str, Any]) -> dict[str, Any]:
        profile_id, pin = body.get("id"), body.get("pin")
        if not isinstance(profile_id, str) or not isinstance(pin, str | None):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Profile and PIN must be text.")
        try:
            return self._profile_fields(self._store().sign_in(profile_id, pin))
        except ProfileError as e:
            raise ApiError(HTTPStatus.UNAUTHORIZED, str(e)) from None

    def _config(self, _: dict[str, Any]) -> dict[str, Any]:
        return {
            "examples": list(self.app.examples),
            "live_modes": list(LIVE_MODES),
            "coming_soon_modes": list(COMING_SOON_MODES),
        }

    def _ask(self, body: dict[str, Any]) -> dict[str, Any]:
        question = body.get("question")
        mode = body.get("mode", "auto")
        if not isinstance(question, str) or not isinstance(mode, str):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Question and mode must be text.")
        if mode in COMING_SOON_MODES:
            raise ApiError(HTTPStatus.BAD_REQUEST, "This mode is coming soon.")
        if mode not in LIVE_MODES:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Unknown mode.")
        question = question.strip()
        if not question:
            return _notice("empty", "Type a question", EMPTY_MESSAGE, mode)
        # Solve needs an equation: without one, a hint instead of a lesson or
        # a refusal, and the tutor is not called. With one, the tutor (and so
        # the router) still decides, as in Auto.
        if mode == "solve" and not extract_equations(question):
            return _notice("hint", "Needs an equation", SOLVE_HINT, mode)
        return {**reply_fields(self.app.ask(question), question), "mode": mode}

    def _quit(self, _: dict[str, Any]) -> dict[str, Any]:
        self.app.stop_soon()
        return {"ok": True}

    def _read_json(self) -> dict[str, Any]:
        # Requiring a JSON content type means another web page cannot post
        # here without a CORS preflight, which this server never answers.
        content_type = self.headers.get("Content-Type", "")
        if content_type.split(";", 1)[0].strip().lower() != "application/json":
            raise ApiError(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "Send JSON.")
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Bad length.") from None
        if length < 0 or length > MAX_BODY_BYTES:
            raise ApiError(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "Too large.")
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Bad JSON.") from None
        if not isinstance(body, dict):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Bad JSON.")
        return body

    def _send_static(self, path: str) -> None:
        name = "index.html" if path == "/" else path.lstrip("/")
        target = (self.app.static_dir / name).resolve()
        if (
            target.parent != self.app.static_dir
            or target.suffix not in CONTENT_TYPES
            or not target.is_file()
        ):
            raise ApiError(HTTPStatus.NOT_FOUND, "Not found.")
        self._send(HTTPStatus.OK, target.read_bytes(), CONTENT_TYPES[target.suffix])

    def _send_json(self, status: HTTPStatus, payload: dict[str, Any]) -> None:
        data = json.dumps(payload).encode("utf-8")
        self._send(status, data, "application/json; charset=utf-8")

    def _send(self, status: HTTPStatus, data: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        for key, value in SECURITY_HEADERS.items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(data)
