from io import BytesIO

import pytest
from PIL import Image

from app.storage import Storage


def png(colour: str = "red") -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (20, 10), colour).save(buffer, "PNG")
    return buffer.getvalue()


def test_saves_an_image_and_reads_it_back(storage: Storage) -> None:
    storage.save_original("a1", 1, ".png", png())
    storage.save_small("a1", 1, storage.read_original("a1", 1))

    assert storage.read_original("a1", 1).getpixel((0, 0)) == (255, 0, 0)
    assert storage.read_small("a1", 1).size == (20, 10)


def test_an_original_is_never_overwritten(storage: Storage) -> None:
    storage.save_original("a1", 1, ".png", png("red"))
    storage.save_original("a1", 1, ".png", png("red"))  # the same photo again is fine

    with pytest.raises(FileExistsError):
        storage.save_original("a1", 1, ".png", png("blue"))
    assert storage.original_file("a1", 1) == (png("red"), "image/png")


@pytest.mark.parametrize("album_id", ["../a", "", "a/b", "A 1"])
def test_bad_album_ids_are_refused(storage: Storage, album_id: str) -> None:
    with pytest.raises(ValueError):
        storage.small_file(album_id, 1)


def test_a_missing_photo_is_reported(storage: Storage) -> None:
    with pytest.raises(FileNotFoundError):
        storage.small_file("a1", 1)
