"""Local web screen for the tutor (no model yet). Needs gradio installed.

Usage: python scripts/tutor_gui.py [--db data/lessons.db]
Opens on http://127.0.0.1 only; nothing is shared. All logic is in
offline_tutor.gui_core; this file only builds the screen.
"""

# gradio is an optional install, so pyright may not find it on every machine.
# pyright also reports gr.themes as "not exported" from gradio; it works at runtime.
# pyright: reportMissingImports=false, reportPrivateImportUsage=false

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

# Must be set before gradio is imported.
os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")

import gradio as gr  # noqa: E402

from offline_tutor import gui_core  # noqa: E402

DEFAULT_DB = ROOT / "data" / "lessons.db"
HOST = "127.0.0.1"

# System fonts only, so the browser does not fetch web fonts.
THEME = gr.themes.Default(
    font=["ui-sans-serif", "system-ui", "sans-serif"],
    font_mono=["ui-monospace", "Consolas", "monospace"],
)


def build_screen(tutor: gui_core.Tutor):
    def reply(question: str) -> str:
        return gui_core.format_result(gui_core.ask(tutor, question))

    with gr.Blocks(title=gui_core.TITLE, analytics_enabled=False) as screen:
        gr.Markdown(f"# {gui_core.TITLE}")
        question = gr.Textbox(
            label="Your question",
            placeholder="Type an equation or a question, then press Enter",
            lines=1,
        )
        submit = gr.Button("Submit", variant="primary")
        with gr.Row():
            example_buttons = [gr.Button(e, size="sm") for e in gui_core.EXAMPLES]
        output = gr.Textbox(label="Reply", lines=12, interactive=False)
        gr.Markdown(gui_core.FOOTER)

        submit.click(reply, inputs=question, outputs=output)
        question.submit(reply, inputs=question, outputs=output)
        for button, example in zip(example_buttons, gui_core.EXAMPLES, strict=True):
            button.click(lambda e=example: e, outputs=question).then(
                reply, inputs=question, outputs=output
            )
    return screen


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    args = parser.parse_args()
    db_path: Path = args.db
    if not db_path.exists():
        sys.exit(f"{db_path} not found; run scripts/build_lessons_db.py first.")
    # Gradio 6 takes the theme in launch(); Blocks(theme=...) only warns.
    build_screen(gui_core.load(db_path)).launch(
        server_name=HOST, share=False, theme=THEME
    )


if __name__ == "__main__":
    main()
