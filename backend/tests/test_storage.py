from io import BytesIO
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from app.storage import Storage


def png(colour: str = "red") -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (20, 10), colour).save(buffer, "PNG")
    return buffer.getvalue()


def test_saves_an_image_and_reads_it_back(tmp_path: Path) -> None:
    storage = Storage(tmp_path)
    storage.save_original("a1", 1, ".png", png())
    storage.save_small("a1", 1, storage.read_original("a1", 1))

    assert storage.read_original("a1", 1).getpixel((0, 0)) == (255, 0, 0)
    assert storage.read_small("a1", 1).size == (20, 10)


def test_an_original_is_never_overwritten(tmp_path: Path) -> None:
    storage = Storage(tmp_path)
    storage.save_original("a1", 1, ".png", png("red"))

    with pytest.raises(FileExistsError):
        storage.save_original("a1", 1, ".png", png("blue"))
    assert storage.original_path("a1", 1).read_bytes() == png("red")


@pytest.mark.parametrize("album_id", ["../a", "", "a/b", "A 1"])
def test_bad_album_ids_are_refused(tmp_path: Path, album_id: str) -> None:
    with pytest.raises(ValueError):
        Storage(tmp_path).small_path(album_id, 1)


def test_embeddings_survive_a_restart(tmp_path: Path) -> None:
    assert Storage(tmp_path).read_embeddings("a1") is None
    Storage(tmp_path).save_embeddings("a1", [3, 7], np.eye(2, dtype=np.float32))

    ids, vectors = Storage(tmp_path).read_embeddings("a1")
    assert ids == [3, 7]
    assert np.array_equal(vectors, np.eye(2))
