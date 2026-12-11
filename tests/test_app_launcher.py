"""Tests for the app launcher. No browser or server is started."""

from pathlib import Path

import offline_tutor_app as launcher
import pytest


def _no_which(name: str) -> str | None:
    return None


def test_nothing_installed_gives_none(tmp_path: Path) -> None:
    env = {"ProgramFiles": str(tmp_path), "LOCALAPPDATA": str(tmp_path)}
    found = launcher.find_browser(
        launcher.EDGE_PATHS, launcher.EDGE_NAMES, env, _no_which
    )
    assert found is None


def test_missing_environment_variables_are_skipped() -> None:
    assert (
        launcher.find_browser(launcher.EDGE_PATHS, launcher.EDGE_NAMES, {}, _no_which)
        is None
    )


def test_standard_install_path_found_first(tmp_path: Path) -> None:
    exe = tmp_path / "Microsoft" / "Edge" / "Application" / "msedge.exe"
    exe.parent.mkdir(parents=True)
    exe.write_bytes(b"")

    def which(name: str) -> str | None:
        raise AssertionError("PATH is only searched when no install path matches")

    found = launcher.find_browser(
        launcher.EDGE_PATHS, launcher.EDGE_NAMES, {"ProgramFiles": str(tmp_path)}, which
    )
    assert found == exe


def test_path_search_is_the_fallback() -> None:
    seen: list[str] = []

    def which(name: str) -> str | None:
        seen.append(name)
        return "C:/made/up/chromium.exe" if name == "chromium" else None

    found = launcher.find_browser(
        launcher.CHROME_PATHS, launcher.CHROME_NAMES, {}, which
    )
    assert found == Path("C:/made/up/chromium.exe")
    assert seen == ["chrome", "google-chrome", "chromium"]


def test_app_command_uses_app_mode_and_window_size() -> None:
    url = "http://127.0.0.1:5555/"
    command = launcher.app_command(Path("made-up-browser.exe"), url)
    assert command == [
        "made-up-browser.exe",
        "--app=http://127.0.0.1:5555/",
        "--window-size=1280,800",
    ]


def test_falls_back_to_default_browser(monkeypatch: pytest.MonkeyPatch) -> None:
    opened: list[str] = []
    monkeypatch.setattr(launcher, "find_browser", lambda *args: None)
    monkeypatch.setattr(launcher.webbrowser, "open", opened.append)
    assert launcher.open_window("http://127.0.0.1:5555/") == "default browser"
    assert opened == ["http://127.0.0.1:5555/"]


def test_failed_launch_tries_the_next_browser(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    started: list[list[str]] = []

    def popen(command: list[str], **kwargs: object) -> None:
        started.append(command)
        if "edge" in command[0]:
            raise OSError("made up launch failure")

    def find(paths: object, names: tuple[str, ...], *args: object) -> Path:
        return Path("made-up-edge.exe" if "msedge" in names else "made-up-chrome.exe")

    monkeypatch.setattr(launcher, "find_browser", find)
    monkeypatch.setattr(launcher.subprocess, "Popen", popen)
    assert launcher.open_window("http://127.0.0.1:5555/") == "Chrome"
    assert [c[0] for c in started] == ["made-up-edge.exe", "made-up-chrome.exe"]


def test_launcher_does_not_use_gradio() -> None:
    source = Path(launcher.__file__).read_text(encoding="utf-8")
    assert "gradio" not in source


def test_running_message() -> None:
    assert launcher.RUNNING_MESSAGE == (
        "Offline Tutor is running; close the window to quit."
    )
