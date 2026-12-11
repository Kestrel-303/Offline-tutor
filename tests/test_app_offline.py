"""Source checks for the app: loopback only, and no outgoing network code."""

import re
from pathlib import Path

import pytest

import offline_tutor.app.server as server

APP_DIR = Path(server.__file__).resolve().parent
LAUNCHER = APP_DIR.parents[2] / "scripts" / "offline_tutor_app.py"
PYTHON_FILES = sorted(APP_DIR.glob("*.py")) + [LAUNCHER]

# Modules that make outgoing connections; the app needs none of them.
NETWORK_MODULES = ("urllib", "http.client", "requests", "httpx", "socket", "ftplib")


@pytest.mark.parametrize("path", PYTHON_FILES, ids=lambda p: p.name)
def test_no_outgoing_network_imports(path: Path) -> None:
    source = path.read_text(encoding="utf-8")
    for module in NETWORK_MODULES:
        pattern = rf"^\s*(import|from)\s+{re.escape(module)}\b"
        assert not re.search(pattern, source, re.MULTILINE), module


@pytest.mark.parametrize("path", PYTHON_FILES, ids=lambda p: p.name)
def test_never_binds_to_all_interfaces(path: Path) -> None:
    source = path.read_text(encoding="utf-8")
    assert "0.0.0.0" not in source
    assert '("", ' not in source


def test_server_host_is_loopback() -> None:
    assert server.HOST == "127.0.0.1"
    assert server.AppServer.__init__.__kwdefaults__ is not None
    assert "host" not in server.AppServer.__init__.__kwdefaults__


@pytest.mark.parametrize("path", PYTHON_FILES, ids=lambda p: p.name)
def test_python_sources_are_ascii(path: Path) -> None:
    path.read_bytes().decode("ascii")
