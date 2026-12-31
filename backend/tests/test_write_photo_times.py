from datetime import datetime
from pathlib import Path

from PIL import Image
from write_photo_times import DATE_TIME_ORIGINAL, EXIF_IFD, write_time


def saved_time(path: Path) -> str | None:
    with Image.open(path) as image:
        return image.getexif().get_ifd(EXIF_IFD).get(DATE_TIME_ORIGINAL)


def test_writes_the_time_and_leaves_the_source_alone(tmp_path: Path) -> None:
    source, target = tmp_path / "in.jpg", tmp_path / "out" / "out.jpg"
    Image.new("RGB", (8, 8)).save(source)
    before = source.read_bytes()

    write_time(source, target, datetime(2026, 2, 10, 10, 40, 3))

    assert saved_time(target) == "2026:02:10 10:40:03"
    assert source.read_bytes() == before


def test_a_blank_time_removes_the_old_one(tmp_path: Path) -> None:
    source, timed, blank = tmp_path / "in.jpg", tmp_path / "timed.jpg", tmp_path / "blank.jpg"
    Image.new("RGB", (8, 8)).save(source)
    write_time(source, timed, datetime(2026, 2, 10, 10, 40))

    write_time(timed, blank, None)

    assert saved_time(blank) is None
