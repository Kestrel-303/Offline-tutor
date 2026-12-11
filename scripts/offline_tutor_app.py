"""Offline Tutor desktop-style app (no model yet).

Usage: python scripts/offline_tutor_app.py [--db data/lessons.db]

Starts the local server on 127.0.0.1, then opens an app-style window with
what is already installed: Microsoft Edge in app mode, else Chrome in app
mode, else the default browser. Closing the window ends the program (the
server stops when the window's pings stop).
"""

import argparse
import os
import shutil
import subprocess
import sys
import webbrowser
from collections.abc import Callable, Mapping
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from offline_tutor import gui_core  # noqa: E402
from offline_tutor.app.profile import ProfileStore  # noqa: E402
from offline_tutor.app.server import AppServer  # noqa: E402
from offline_tutor.tutor import TutorReply, answer  # noqa: E402

DEFAULT_DB = ROOT / "data" / "lessons.db"
DEFAULT_PROFILES = ROOT / "data" / "profiles.json"
WINDOW_SIZE = "1280,800"
RUNNING_MESSAGE = "Offline Tutor is running; close the window to quit."

# (environment variable, path under it) for each standard install place.
EDGE_PATHS = (
    ("ProgramFiles(x86)", r"Microsoft\Edge\Application\msedge.exe"),
    ("ProgramFiles", r"Microsoft\Edge\Application\msedge.exe"),
    ("LOCALAPPDATA", r"Microsoft\Edge\Application\msedge.exe"),
)
CHROME_PATHS = (
    ("ProgramFiles", r"Google\Chrome\Application\chrome.exe"),
    ("ProgramFiles(x86)", r"Google\Chrome\Application\chrome.exe"),
    ("LOCALAPPDATA", r"Google\Chrome\Application\chrome.exe"),
)
EDGE_NAMES = ("msedge",)
CHROME_NAMES = ("chrome", "google-chrome", "chromium")


def find_browser(
    install_paths: tuple[tuple[str, str], ...],
    names: tuple[str, ...],
    env: Mapping[str, str] = os.environ,
    which: Callable[[str], str | None] = shutil.which,
) -> Path | None:
    """The first installed copy, from standard paths then PATH; None if none."""
    for var, relative in install_paths:
        base = env.get(var)
        if base and (Path(base) / relative).is_file():
            return Path(base) / relative
    for name in names:
        found = which(name)
        if found:
            return Path(found)
    return None


def app_command(browser: Path, url: str) -> list[str]:
    return [str(browser), f"--app={url}", f"--window-size={WINDOW_SIZE}"]


def open_window(url: str) -> str:
    """Open the app window; return which way it was opened. Never raises."""
    for label, paths, names in (
        ("Microsoft Edge", EDGE_PATHS, EDGE_NAMES),
        ("Chrome", CHROME_PATHS, CHROME_NAMES),
    ):
        browser = find_browser(paths, names)
        if browser is None:
            continue
        try:
            subprocess.Popen(
                app_command(browser, url),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return label
        except OSError:
            continue
    try:
        webbrowser.open(url)
    except webbrowser.Error:
        pass
    return "default browser"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--profiles", type=Path, default=DEFAULT_PROFILES)
    args = parser.parse_args()
    db_path: Path = args.db
    if not db_path.exists():
        sys.exit(f"{db_path} not found; run scripts/build_lessons_db.py first.")
    tutor = gui_core.load(db_path)

    def ask(question: str) -> TutorReply:
        return answer(question, tutor.lexicon, tutor.db_path)

    server = AppServer(ask, profiles=ProfileStore(args.profiles))
    open_window(server.url)
    print(RUNNING_MESSAGE)
    try:
        server.run()
    except KeyboardInterrupt:
        server.server_close()


if __name__ == "__main__":
    main()
