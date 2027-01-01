from io import BytesIO

import pytest
from helpers import jpg, zip_of

from app import config
from app.checks import BadZip, check_zip, without_relations


def test_a_normal_zip_passes() -> None:
    check_zip(BytesIO(zip_of({"wedding/1.jpg": jpg()})))


def test_a_file_that_is_not_a_zip_is_refused() -> None:
    with pytest.raises(BadZip, match="not a valid ZIP"):
        check_zip(BytesIO(b"hello"))


@pytest.mark.parametrize("name", ["../1.jpg", "/1.jpg", "a/../../1.jpg", "..\\1.jpg", "C:\\1.jpg"])
def test_paths_that_leave_the_folder_are_refused(name: str) -> None:
    with pytest.raises(BadZip, match="leaves the album folder"):
        check_zip(BytesIO(zip_of({name: jpg()})))


def test_an_empty_zip_is_refused() -> None:
    with pytest.raises(BadZip, match="empty"):
        check_zip(BytesIO(zip_of({"__MACOSX/._1.jpg": b"x"})))


def test_a_zip_too_large_once_unpacked_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "MAX_UNPACKED_BYTES", 10)
    with pytest.raises(BadZip, match="once unpacked"):
        check_zip(BytesIO(zip_of({"1.jpg": jpg()})))


@pytest.mark.parametrize(("name", "reason"), [("a.heic", "HEIC"), ("a.pdf", "no JPG or PNG")])
def test_a_zip_without_photos_says_why(name: str, reason: str) -> None:
    with pytest.raises(BadZip, match=reason):
        check_zip(BytesIO(zip_of({name: b"x"})))


def test_guessed_relations_are_dropped_until_the_user_names_them() -> None:
    text = "A warm moment. The bride and her mother smile! Lovely colours."
    assert without_relations(text, []) == "A warm moment. Lovely colours."
    assert without_relations(text, ["Mother"]) == text
    assert without_relations("Golden season moments", []) == "Golden season moments"
