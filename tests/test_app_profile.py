"""Tests for the local profile store. Every name and PIN here is made up."""

import json
from pathlib import Path

import pytest

from offline_tutor.app.profile import (
    MAX_NAME_LENGTH,
    PBKDF2_ITERATIONS,
    Profile,
    ProfileError,
    ProfileStore,
)

# Fewer rounds keep the tests quick; the default is checked separately.
FAST = 1_000


def _store(tmp_path: Path) -> ProfileStore:
    return ProfileStore(tmp_path / "data" / "profiles.json", iterations=FAST)


def test_no_file_means_no_profiles(tmp_path: Path) -> None:
    store = _store(tmp_path)
    assert store.profiles() == []
    assert not store.path.exists()


def test_create_without_pin_and_sign_in(tmp_path: Path) -> None:
    store = _store(tmp_path)
    made = store.create("  Made   Up  Student ")
    assert made.name == "Made Up Student"
    assert made.has_pin is False
    assert store.profiles() == [made]
    assert store.sign_in(made.id) == made
    assert store.sign_in(made.id, "9999") == made  # no PIN set, any PIN is ignored


def test_several_profiles_survive_a_new_store(tmp_path: Path) -> None:
    first = _store(tmp_path).create("Made Up One")
    second = _store(tmp_path).create("Made Up Two", "4321")
    assert _store(tmp_path).profiles() == [first, second]
    assert first.id != second.id


def test_right_pin_accepted(tmp_path: Path) -> None:
    store = _store(tmp_path)
    made = store.create("Made Up Pin", "2580")
    assert made.has_pin is True
    assert store.sign_in(made.id, "2580") == Profile(made.id, "Made Up Pin", True)


@pytest.mark.parametrize("pin", [None, "", "2581", "02580", "258"])
def test_wrong_pin_rejected(tmp_path: Path, pin: str | None) -> None:
    store = _store(tmp_path)
    made = store.create("Made Up Pin", "2580")
    with pytest.raises(ProfileError):
        store.sign_in(made.id, pin)


def test_unknown_profile_rejected(tmp_path: Path) -> None:
    with pytest.raises(ProfileError):
        _store(tmp_path).sign_in("made-up-id")


def test_file_holds_a_salted_hash_not_the_pin(tmp_path: Path) -> None:
    store = _store(tmp_path)
    store.create("Made Up A", "135790")
    store.create("Made Up B", "135790")
    raw = store.path.read_text(encoding="utf-8")
    assert "135790" not in raw
    a, b = json.loads(raw)["profiles"]
    assert a["pin"]["hash"] != "135790"
    assert len(bytes.fromhex(a["pin"]["hash"])) == 32  # SHA-256 output
    # Same PIN, different salt, different hash.
    assert a["pin"]["salt"] != b["pin"]["salt"]
    assert a["pin"]["hash"] != b["pin"]["hash"]


def test_file_holds_only_name_id_and_pin_hash(tmp_path: Path) -> None:
    store = _store(tmp_path)
    store.create("Made Up Plain")
    store.create("Made Up Locked", "1111")
    data = json.loads(store.path.read_text(encoding="utf-8"))
    assert set(data) == {"version", "profiles"}
    for record in data["profiles"]:
        assert set(record) <= {"id", "name", "pin"}
        if "pin" in record:
            assert set(record["pin"]) == {"salt", "hash", "iterations"}


def test_default_iterations_are_strong_enough() -> None:
    assert PBKDF2_ITERATIONS >= 100_000


def test_duplicate_name_rejected_ignoring_case(tmp_path: Path) -> None:
    store = _store(tmp_path)
    store.create("Made Up Name")
    with pytest.raises(ProfileError):
        store.create("made up  NAME")


@pytest.mark.parametrize(
    "name", ["", "   ", "x" * (MAX_NAME_LENGTH + 1), "made\u0000up"]
)
def test_bad_names_rejected(tmp_path: Path, name: str) -> None:
    with pytest.raises(ProfileError):
        _store(tmp_path).create(name)


def test_non_ascii_name_kept(tmp_path: Path) -> None:
    store = _store(tmp_path)
    made = store.create("Made \u00c9 Up")
    assert _store(tmp_path).profiles()[0].name == "Made \u00c9 Up" == made.name


@pytest.mark.parametrize(
    "pin", ["123", "123456789", "12a4", "\u0661\u0662\u0663\u0664"]
)
def test_bad_pins_rejected(tmp_path: Path, pin: str) -> None:
    store = _store(tmp_path)
    with pytest.raises(ProfileError):
        store.create("Made Up", pin)
    assert store.profiles() == []


def test_no_temporary_file_left_behind(tmp_path: Path) -> None:
    store = _store(tmp_path)
    store.create("Made Up")
    assert sorted(p.name for p in store.path.parent.iterdir()) == ["profiles.json"]
