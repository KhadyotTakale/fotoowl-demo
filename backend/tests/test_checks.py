from pathlib import Path

import pytest
from helpers import jpg, write_zip

from app import config
from app.checks import BadZip, check_zip, without_relations


def test_a_normal_zip_passes(tmp_path: Path) -> None:
    check_zip(write_zip(tmp_path / "a.zip", {"wedding/1.jpg": jpg()}))


def test_a_file_that_is_not_a_zip_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "a.zip"
    path.write_bytes(b"hello")
    with pytest.raises(BadZip, match="not a valid ZIP"):
        check_zip(path)


@pytest.mark.parametrize("name", ["../1.jpg", "/1.jpg", "a/../../1.jpg", "..\\1.jpg", "C:\\1.jpg"])
def test_paths_that_leave_the_folder_are_refused(tmp_path: Path, name: str) -> None:
    with pytest.raises(BadZip, match="leaves the album folder"):
        check_zip(write_zip(tmp_path / "a.zip", {name: jpg()}))


def test_an_empty_zip_is_refused(tmp_path: Path) -> None:
    with pytest.raises(BadZip, match="empty"):
        check_zip(write_zip(tmp_path / "a.zip", {"__MACOSX/._1.jpg": b"x"}))


def test_a_zip_too_large_once_unpacked_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(config, "MAX_UNPACKED_BYTES", 10)
    with pytest.raises(BadZip, match="once unpacked"):
        check_zip(write_zip(tmp_path / "a.zip", {"1.jpg": jpg()}))


@pytest.mark.parametrize(("name", "reason"), [("a.heic", "HEIC"), ("a.pdf", "no JPG or PNG")])
def test_a_zip_without_photos_says_why(tmp_path: Path, name: str, reason: str) -> None:
    with pytest.raises(BadZip, match=reason):
        check_zip(write_zip(tmp_path / "a.zip", {name: b"x"}))


def test_guessed_relations_are_dropped_until_the_user_names_them() -> None:
    text = "A warm moment. The bride and her mother smile! Lovely colours."
    assert without_relations(text, []) == "A warm moment. Lovely colours."
    assert without_relations(text, ["Mother"]) == text
    assert without_relations("Golden season moments", []) == "Golden season moments"
