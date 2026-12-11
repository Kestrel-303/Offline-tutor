"""Tests for the static screens: offline-only, ASCII, and the right items live.

Reads the files only; no browser is started.
"""

import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path

import pytest

from offline_tutor.app.server import CONTENT_TYPES, STATIC_DIR, AppServer
from offline_tutor.gui_core import EXAMPLES
from offline_tutor.tutor import TutorReply

STATIC_FILES = sorted(p for p in STATIC_DIR.iterdir() if p.is_file())
URL = re.compile(r"[a-z][a-z0-9+.-]*://[^\s\"'<>)]*", re.IGNORECASE)
LOCAL_URL = re.compile(r"https?://(127\.0\.0\.1|localhost)([:/]|$)", re.IGNORECASE)
VOID_TAGS = {"meta", "link", "input", "br", "img", "hr"}


@dataclass
class Node:
    tag: str
    attrs: dict[str, str]
    children: list["Node"] = field(default_factory=list)
    texts: list[str] = field(default_factory=list)

    @property
    def classes(self) -> set[str]:
        return set(self.attrs.get("class", "").split())

    def text(self) -> str:
        parts = self.texts + [c.text() for c in self.children]
        return " ".join(" ".join(parts).split())

    def walk(self):
        yield self
        for child in self.children:
            yield from child.walk()


class TreeBuilder(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.root = Node("root", {})
        self.stack = [self.root]

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        node = Node(tag, {k: v or "" for k, v in attrs})
        self.stack[-1].children.append(node)
        if tag not in VOID_TAGS:
            self.stack.append(node)

    def handle_endtag(self, tag: str) -> None:
        if tag in VOID_TAGS:
            return
        assert self.stack[-1].tag == tag, f"unbalanced </{tag}>"
        self.stack.pop()

    def handle_data(self, data: str) -> None:
        self.stack[-1].texts.append(data)


def _page() -> Node:
    builder = TreeBuilder()
    builder.feed((STATIC_DIR / "index.html").read_text(encoding="utf-8"))
    builder.close()
    assert builder.stack == [builder.root]
    return builder.root


def _screen(screen_id: str) -> Node:
    return next(n for n in _page().walk() if n.attrs.get("id") == screen_id)


def _cards(screen_id: str) -> dict[str, Node]:
    """Each card in a screen, keyed by its text without the badge."""
    cards = {}
    for node in _screen(screen_id).walk():
        if "card" in node.classes:
            key = node.text().replace("Coming soon", "").strip()
            cards[key] = node
    return cards


def test_expected_static_files_exist() -> None:
    names = {p.name for p in STATIC_FILES}
    assert {"index.html", "app.css", "app.js", "ping-worker.js"} <= names
    assert all(p.suffix in CONTENT_TYPES for p in STATIC_FILES)


@pytest.mark.parametrize("path", STATIC_FILES, ids=lambda p: p.name)
def test_static_file_is_ascii(path: Path) -> None:
    path.read_bytes().decode("ascii")


@pytest.mark.parametrize("path", STATIC_FILES, ids=lambda p: p.name)
def test_no_outside_urls(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    outside = [u for u in URL.findall(text) if not LOCAL_URL.match(u)]
    assert outside == []
    # Protocol-relative links ("//host/file") would also leave the computer.
    assert not re.search(r"""(src|href)\s*=\s*["']?//""", text)
    assert not re.search(r"""(fetch|Worker)\(\s*["']//""", text)


@pytest.mark.parametrize("path", STATIC_FILES, ids=lambda p: p.name)
def test_no_outside_resources(path: Path) -> None:
    text = path.read_text(encoding="utf-8").lower()
    assert "@import" not in text
    assert "url(" not in text
    assert "@font-face" not in text
    assert "<img" not in text
    assert "<iframe" not in text


def test_scripts_and_styles_are_local_files() -> None:
    page = _page()
    sources = [n.attrs["src"] for n in page.walk() if n.tag == "script"]
    links = [n.attrs["href"] for n in page.walk() if n.tag == "link"]
    assert sources == ["app.js"]
    assert links == ["app.css"]
    # The CSP blocks inline scripts and inline styles, so there must be none.
    assert all(
        not n.texts or not "".join(n.texts).strip()
        for n in page.walk()
        if n.tag == "script"
    )
    assert not any("style" in n.attrs for n in page.walk())
    assert not any(n.tag == "style" for n in page.walk())


def test_sign_in_screen_wording() -> None:
    text = _screen("screen-signin").text()
    assert "Offline Tutor" in text
    assert "Everything stays on this computer. Nothing is sent anywhere." in text
    assert "New profile" in text
    assert "Continue as guest" in text
    assert "(optional)" in text


def test_footer_wording() -> None:
    footer = next(n for n in _page().walk() if n.tag == "footer")
    assert footer.text() == (
        "Designed for students with little or no internet. Runs fully offline."
    )


def test_no_claims_about_results() -> None:
    for path in STATIC_FILES:
        text = path.read_text(encoding="utf-8").lower()
        assert "helped" not in text
        assert "helps students" not in text


def test_header_has_quit_and_crumbs() -> None:
    page = _page()
    ids = {n.attrs.get("id") for n in page.walk()}
    assert {"quit", "crumbs", "who-name", "switch-profile"} <= ids


def _assert_live(card: Node) -> None:
    assert card.tag == "button"
    assert "card-live" in card.classes
    assert "Coming soon" not in card.text()
    assert "data-go" in card.attrs


def _assert_soon(card: Node) -> None:
    # Not a button and not focusable, so it cannot be clicked or tabbed to.
    assert card.tag == "div"
    assert "card-soon" in card.classes
    assert card.attrs.get("aria-disabled") == "true"
    assert "tabindex" not in card.attrs
    assert "data-go" not in card.attrs
    badges = [n for n in card.walk() if "badge-soon" in n.classes]
    assert [b.text() for b in badges] == ["Coming soon"]


def test_home_only_grade_9_is_live() -> None:
    assert "Welcome to Offline Tutor" in _screen("screen-home").text()
    cards = _cards("screen-home")
    assert set(cards) == {"Grade 9 Start here", "Grade 10", "Grade 11", "Grade 12"}
    _assert_live(cards["Grade 9 Start here"])
    for grade in ("Grade 10", "Grade 11", "Grade 12"):
        _assert_soon(cards[grade])


def test_subjects_only_maths_is_live() -> None:
    cards = _cards("screen-subjects")
    soon = {"English", "Physics", "Chemistry", "Biology", "Geography", "History"}
    assert set(cards) == {"Maths Open"} | soon
    _assert_live(cards["Maths Open"])
    for subject in soon:
        _assert_soon(cards[subject])


def test_maths_has_one_topic_leading_to_chat() -> None:
    cards = list(_cards("screen-topics").values())
    assert len(cards) == 1
    _assert_live(cards[0])
    assert cards[0].attrs["data-go"] == "chat"
    assert cards[0].text().startswith("Linear equations")


def test_chat_modes() -> None:
    chat = _screen("screen-chat")
    radios = {
        n.attrs["value"]: n
        for n in chat.walk()
        if n.tag == "input" and n.attrs.get("name") == "mode"
    }
    assert list(radios) == ["auto", "study_plan", "explain", "solve"]
    assert "checked" in radios["auto"].attrs
    assert "disabled" not in radios["auto"].attrs
    assert "disabled" not in radios["solve"].attrs
    assert "disabled" in radios["study_plan"].attrs
    assert "disabled" in radios["explain"].attrs
    labels = [n for n in chat.walk() if "mode" in n.classes]
    soon = {
        n.text().replace("Coming soon", "").strip()
        for n in labels
        if "mode-soon" in n.classes
    }
    assert soon == {"Study plan", "Explain"}
    for label in labels:
        has_badge = any("badge-soon" in n.classes for n in label.walk())
        assert has_badge == ("mode-soon" in label.classes)


def test_chat_has_input_and_send() -> None:
    chat = _screen("screen-chat")
    form = next(n for n in chat.walk() if n.tag == "form")
    assert any(
        n.tag == "input" and n.attrs.get("id") == "question" for n in form.walk()
    )
    send = next(n for n in form.walk() if n.tag == "button")
    assert send.attrs.get("type") == "submit"  # Enter in the input sends
    assert send.text() == "Send"


def test_server_offers_the_gradio_examples_by_default() -> None:
    def ask(question: str) -> TutorReply:
        raise AssertionError("not called")

    server = AppServer(ask)
    try:
        assert server.examples == EXAMPLES
        assert server.static_dir == STATIC_DIR
    finally:
        server.server_close()


def _source(name: str) -> str:
    return (STATIC_DIR / name).read_text(encoding="utf-8")


def test_thinking_indicator_is_animated_and_respects_reduced_motion() -> None:
    js, css = _source("app.js"), _source("app.css")
    assert 'el("span", "thinking")' in js
    assert "@keyframes thinking" in css
    assert "prefers-reduced-motion: reduce" in css


def test_replies_replace_the_thinking_message_in_place() -> None:
    js = _source("app.js")
    # The pending message is filled, not removed and added again.
    assert "pending.remove()" not in js
    assert "showReply(pending, reply)" in js


def test_newest_message_scrolls_smoothly_and_replies_can_be_copied() -> None:
    js = _source("app.js")
    assert '"smooth"' in js
    assert "copyButton(reply.text)" in js
    assert "navigator.clipboard" in js


def test_chat_list_keeps_a_steady_layout() -> None:
    css = _source("app.css")
    assert "scrollbar-gutter: stable" in css
    assert "flex: 1 1 0;" in css
