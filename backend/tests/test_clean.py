from datetime import datetime
from io import BytesIO
from pathlib import Path

import pytest
from helpers import jpg, zip_of
from PIL import Image

from app.models import Photo, SkippedFile
from app.steps.clean import clean_photos
from app.storage import Storage


def clean(tmp_path: Path, files: dict[str, bytes]) -> tuple[list[Photo], list[SkippedFile]]:
    storage = Storage(tmp_path)
    storage.save_upload("a1", BytesIO(zip_of(files)))
    return clean_photos("a1", storage)


def test_keeps_photos_and_reports_the_rest(tmp_path: Path) -> None:
    files = {"b.jpg": jpg(), "a.jpg": jpg(), "list.pdf": b"%PDF-1.7", "cut.jpg": jpg()[:200]}
    photos, skipped = clean(tmp_path, files)

    assert [(photo.id, photo.file_name) for photo in photos] == [(1, "a.jpg"), (2, "b.jpg")]
    assert {item.file_name for item in skipped} == {"list.pdf", "cut.jpg"}


def test_reads_the_time_and_allows_a_missing_one(tmp_path: Path) -> None:
    files = {"1.jpg": jpg(taken_at="2026:02:10 10:40:03"), "2.jpg": jpg()}
    photos, _ = clean(tmp_path, files)

    assert photos[0].taken_at == datetime(2026, 2, 10, 10, 40, 3)
    assert photos[1].taken_at is None


def test_turns_photos_upright_and_shrinks_them(tmp_path: Path) -> None:
    image = Image.new("RGB", (3000, 1500))
    exif = image.getexif()
    exif[0x0112] = 6  # the camera was held sideways
    buffer = BytesIO()
    image.save(buffer, "JPEG", exif=exif)
    photos, _ = clean(tmp_path, {"1.jpg": buffer.getvalue()})

    assert (photos[0].width, photos[0].height) == (512, 1024)
    assert Storage(tmp_path).read_small("a1", 1).size == (512, 1024)
    assert Storage(tmp_path).original_path("a1", 1).read_bytes() == buffer.getvalue()


def test_a_zip_without_photos_fails(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="No usable photos"):
        clean(tmp_path, {"list.pdf": b"%PDF"})
