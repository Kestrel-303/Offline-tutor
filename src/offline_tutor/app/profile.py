"""Local profiles: a display name plus an optional PIN, kept in one JSON file.

Profiles live only on this computer (data/profiles.json); there is no cloud
and no sync. The file never holds questions, answers or reply text.

The PIN is a convenience lock so students sharing one laptop do not open
each other's profile by mistake. It is NOT security: anyone with access to
the file or the computer can get past it. It is still stored only as a
salted PBKDF2 hash, never as the PIN itself.
"""

import hashlib
import hmac
import json
import os
import secrets
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

FILE_VERSION = 1
PBKDF2_ITERATIONS = 200_000
SALT_BYTES = 16
MAX_NAME_LENGTH = 40
PIN_LENGTHS = range(4, 9)


class ProfileError(ValueError):
    """A request the student can fix, with a message fit for the screen."""


@dataclass(frozen=True)
class Profile:
    id: str
    name: str
    has_pin: bool


def _hash_pin(pin: str, salt: bytes, iterations: int) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", pin.encode("utf-8"), salt, iterations)


def clean_name(name: str) -> str:
    name = " ".join(name.split())
    if not name:
        raise ProfileError("Please type a name.")
    if len(name) > MAX_NAME_LENGTH:
        raise ProfileError(f"Please use at most {MAX_NAME_LENGTH} characters.")
    if not name.isprintable():
        raise ProfileError("Please use letters, numbers and spaces.")
    return name


def check_pin(pin: str) -> str:
    if not (pin.isascii() and pin.isdigit() and len(pin) in PIN_LENGTHS):
        raise ProfileError("A PIN is 4 to 8 digits.")
    return pin


class ProfileStore:
    def __init__(self, path: Path, iterations: int = PBKDF2_ITERATIONS) -> None:
        self.path = path
        self.iterations = iterations
        self._lock = threading.Lock()

    def profiles(self) -> list[Profile]:
        with self._lock:
            return [self._profile(r) for r in self._load()]

    def create(self, name: str, pin: str | None = None) -> Profile:
        name = clean_name(name)
        record: dict[str, Any] = {"id": secrets.token_hex(8), "name": name}
        if pin:
            salt = secrets.token_bytes(SALT_BYTES)
            record["pin"] = {
                "salt": salt.hex(),
                "hash": _hash_pin(check_pin(pin), salt, self.iterations).hex(),
                "iterations": self.iterations,
            }
        with self._lock:
            records = self._load()
            if any(r["name"].casefold() == name.casefold() for r in records):
                raise ProfileError("A profile with that name already exists.")
            records.append(record)
            self._save(records)
        return self._profile(record)

    def sign_in(self, profile_id: str, pin: str | None = None) -> Profile:
        """The profile, if it exists and the PIN (when it has one) matches."""
        with self._lock:
            record = next((r for r in self._load() if r["id"] == profile_id), None)
        if record is None:
            raise ProfileError("That profile was not found.")
        stored = record.get("pin")
        if stored is not None:
            expected = bytes.fromhex(stored["hash"])
            given = _hash_pin(
                pin or "", bytes.fromhex(stored["salt"]), int(stored["iterations"])
            )
            if not hmac.compare_digest(given, expected):
                raise ProfileError("That PIN is not right. Please try again.")
        return self._profile(record)

    @staticmethod
    def _profile(record: dict[str, Any]) -> Profile:
        return Profile(record["id"], record["name"], record.get("pin") is not None)

    def _load(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        data = json.loads(self.path.read_text(encoding="utf-8"))
        return list(data.get("profiles", []))

    def _save(self, records: list[dict[str, Any]]) -> None:
        # Write a temporary file first so a crash never leaves half a file.
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        data = {"version": FILE_VERSION, "profiles": records}
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)
