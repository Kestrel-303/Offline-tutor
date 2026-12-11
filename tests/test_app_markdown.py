"""Tests for the drawing code in app.js, run with node and a tiny fake page.

The fake page records every element made and fails on any use of innerHTML,
so these tests also prove the drawing never parses text as HTML. Skipped if
node is not installed. Every text here is made up.
"""

import json
import shutil
import subprocess
from typing import Any

import pytest

from offline_tutor.app.server import STATIC_DIR

APP_JS = STATIC_DIR / "app.js"
NODE = shutil.which("node")

# Loads app.js under node with a fake document, runs each case and prints
# the drawn tree as JSON: text nodes are strings, elements are
# [tag, className, attributes, children].
HARNESS = r"""
"use strict";
var made = [];
function FakeNode(tag) {
  this.tagName = tag; this.className = ""; this.attrs = {};
  this.childNodes = []; this.data = "";
}
FakeNode.prototype.appendChild = function (child) {
  this.childNodes.push(child); return child;
};
FakeNode.prototype.setAttribute = function (k, v) { this.attrs[k] = String(v); };
Object.defineProperty(FakeNode.prototype, "textContent", {
  get: function () {
    if (this.tagName === "#text") { return this.data; }
    return this.childNodes.map(function (c) { return c.textContent; }).join("");
  },
  set: function (value) {
    this.childNodes = [];
    if (value !== "") { this.childNodes.push(document.createTextNode(value)); }
  }
});
Object.defineProperty(FakeNode.prototype, "innerHTML", {
  get: function () { throw new Error("innerHTML read"); },
  set: function () { throw new Error("innerHTML written"); }
});
global.document = {
  createElement: function (tag) { made.push(tag); return new FakeNode(tag); },
  createTextNode: function (text) {
    var node = new FakeNode("#text"); node.data = String(text); return node;
  }
};
function dump(node) {
  if (node.tagName === "#text") { return node.data; }
  return [node.tagName, node.className, node.attrs, node.childNodes.map(dump)];
}
var app = require(APP_JS);
var cases = JSON.parse(CASES);
var out = cases.map(function (c) {
  made = [];
  var root = new FakeNode("div");
  app[c.fn].apply(null, [root].concat(c.args));
  // Draw the same text twice: a redraw must replace, not add.
  if (c.redraw) { app[c.fn].apply(null, [root].concat(c.args)); }
  return { tree: dump(root).slice(3)[0], made: made };
});
process.stdout.write(JSON.stringify(out));
"""


def run_cases(cases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if NODE is None:
        pytest.skip("node is not installed; the app.js drawing tests were skipped")
    script = HARNESS.replace("APP_JS", json.dumps(str(APP_JS))).replace(
        "CASES", json.dumps(json.dumps(cases))
    )
    result = subprocess.run(
        [NODE, "-"],
        input=script,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def md(text: str, redraw: bool = False) -> list[Any]:
    """The children drawn for one Markdown-lite text."""
    return run_cases([{"fn": "renderMarkdown", "args": [text], "redraw": redraw}])[0][
        "tree"
    ]


def test_paragraphs_join_lines_and_split_at_blank_lines() -> None:
    assert md("one made up line\nand its next line\n\nsecond paragraph") == [
        ["p", "", {}, ["one made up line", " and its next line"]],
        ["p", "", {}, ["second paragraph"]],
    ]


def test_heading_bold_and_code() -> None:
    assert md("## Made up heading\nSolve **now**: `2y + 1 = 5`") == [
        ["h3", "md-heading", {}, ["Made up heading"]],
        [
            "p",
            "",
            {},
            [
                "Solve ",
                ["strong", "", {}, ["now"]],
                ": ",
                ["code", "", {}, ["2y + 1 = 5"]],
            ],
        ],
    ]


def test_bullet_and_numbered_lists() -> None:
    assert md("- first\n- second\n\n3. third\n4. fourth") == [
        [
            "ul",
            "md-list",
            {},
            [["li", "", {}, ["first"]], ["li", "", {}, ["second"]]],
        ],
        [
            "ol",
            "md-list",
            {"start": "3"},
            [["li", "", {}, ["third"]], ["li", "", {}, ["fourth"]]],
        ],
    ]


def test_callout_lines_join() -> None:
    assert md("> made up tip\n> more of it") == [
        [
            "blockquote",
            "md-callout",
            {},
            [["p", "", {}, ["made up tip", " more of it"]]],
        ]
    ]


def test_equations_are_not_mistaken_for_lists() -> None:
    assert md("-3y = 6\n2.5 = y") == [["p", "", {}, ["-3y = 6", " 2.5 = y"]]]


def test_script_text_stays_plain_text() -> None:
    text = '<script>alert("made up")</script> <b>x</b>'
    (result,) = run_cases([{"fn": "renderMarkdown", "args": [text]}])
    assert result["tree"] == [["p", "", {}, [text]]]
    assert result["made"] == ["p"]


def test_unclosed_markers_show_as_text_while_text_grows() -> None:
    assert md("so far **bol") == [["p", "", {}, ["so far **bol"]]]
    assert md("so far **bold**") == [
        ["p", "", {}, ["so far ", ["strong", "", {}, ["bold"]]]]
    ]


def test_redraw_replaces_old_content() -> None:
    assert md("only once", redraw=True) == [["p", "", {}, ["only once"]]]


SOLVED = {
    "kind": "solved",
    "text": "made up plain text",
    "title": "Solving: 2y + 1 = 5",
    "steps": [
        {"label": "Made up first step", "math": "2y = 4"},
        {"label": "Made up step without math", "math": None},
    ],
    "answer": "y = 2",
    "check": "made up check line",
}


def test_solved_card_is_drawn_from_the_fields() -> None:
    (result,) = run_cases([{"fn": "renderReply", "args": [SOLVED]}])
    assert result["tree"] == [
        ["h3", "md-heading", {}, ["Solving: 2y + 1 = 5"]],
        [
            "ol",
            "md-list steps",
            {},
            [
                [
                    "li",
                    "",
                    {},
                    [
                        ["span", "step-label", {}, ["Made up first step"]],
                        ["code", "step-math", {}, ["2y = 4"]],
                    ],
                ],
                [
                    "li",
                    "",
                    {},
                    [["span", "step-label", {}, ["Made up step without math"]]],
                ],
            ],
        ],
        [
            "div",
            "answer-box",
            {},
            [
                ["span", "answer-label", {}, ["Answer"]],
                ["span", "answer-value", {}, ["y = 2"]],
            ],
        ],
        [
            "p",
            "check",
            {},
            [
                ["span", "tick", {"aria-hidden": "true"}, ["\u2705"]],
                " Check: made up check line",
            ],
        ],
    ]


def test_solved_without_fields_and_other_kinds_draw_the_text() -> None:
    bare = {**SOLVED, "title": None, "steps": []}
    other = {"kind": "refusal", "text": "made up **refusal**"}
    results = run_cases(
        [
            {"fn": "renderReply", "args": [bare]},
            {"fn": "renderReply", "args": [other]},
        ]
    )
    assert results[0]["tree"] == [["p", "", {}, ["made up plain text"]]]
    assert results[1]["tree"] == [
        ["p", "", {}, ["made up ", ["strong", "", {}, ["refusal"]]]]
    ]


def test_lesson_card_shows_title_and_one_line() -> None:
    lesson = {
        "kind": "lesson",
        "title": "9.9 Made up section",
        "text": "9.9 Made up section\nA written explanation will appear here soon.",
    }
    (result,) = run_cases([{"fn": "renderReply", "args": [lesson]}])
    assert result["tree"] == [
        ["h3", "md-heading", {}, ["9.9 Made up section"]],
        ["p", "lesson-note", {}, ["A written explanation will appear here soon."]],
    ]


def test_app_js_never_uses_html_parsing() -> None:
    source = APP_JS.read_text(encoding="utf-8")
    for word in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write"):
        assert word not in source
