from datetime import datetime
from io import BytesIO

import pytest
from helpers import jpg, zip_of
from PIL import Image

from app.models import Photo, SkippedFile
from app.steps.clean import clean_photos
from app.storage import Storage


def clean(storage: Storage, files: dict[str, bytes]) -> tuple[list[Photo], list[SkippedFile]]:
    storage.save_upload("a1", BytesIO(zip_of(files)))
    return clean_photos("a1", storage)


def test_keeps_photos_and_reports_the_rest(storage: Storage) -> None:
    files = {"b.jpg": jpg(), "a.jpg": jpg(), "list.pdf": b"%PDF-1.7", "cut.jpg": jpg()[:200]}
    photos, skipped = clean(storage, files)

    assert [(photo.id, photo.file_name) for photo in photos] == [(1, "a.jpg"), (2, "b.jpg")]
    assert {item.file_name for item in skipped} == {"list.pdf", "cut.jpg"}


def test_reads_the_time_and_allows_a_missing_one(storage: Storage) -> None:
    files = {"1.jpg": jpg(taken_at="2026:02:10 10:40:03"), "2.jpg": jpg()}
    photos, _ = clean(storage, files)

    assert photos[0].taken_at == datetime(2026, 2, 10, 10, 40, 3)
    assert photos[1].taken_at is None


def test_turns_photos_upright_and_shrinks_them(storage: Storage) -> None:
    image = Image.new("RGB", (3000, 1500))
    exif = image.getexif()
    exif[0x0112] = 6  # the camera was held sideways
    buffer = BytesIO()
    image.save(buffer, "JPEG", exif=exif)
    photos, _ = clean(storage, {"1.jpg": buffer.getvalue()})

    assert (photos[0].width, photos[0].height) == (512, 1024)
    assert storage.read_small("a1", 1).size == (512, 1024)
    assert storage.original_file("a1", 1) == (buffer.getvalue(), "image/jpeg")


def test_a_photo_that_cannot_be_saved_stops_the_step(
    storage: Storage, monkeypatch: pytest.MonkeyPatch
) -> None:
    def full(*_: object) -> None:
        raise OSError("The storage is full")

    monkeypatch.setattr(storage, "save_original", full)
    with pytest.raises(OSError, match="full"):
        clean(storage, {"1.jpg": jpg()})


def test_a_zip_without_photos_fails(storage: Storage) -> None:
    with pytest.raises(ValueError, match="could be opened"):
        clean(storage, {"list.pdf": b"%PDF"})
