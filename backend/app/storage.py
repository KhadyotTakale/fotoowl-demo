"""The only code that reads and writes photo files."""

import os
import re
import shutil
import zipfile
from collections.abc import Iterable
from io import BytesIO
from pathlib import Path, PurePosixPath
from typing import BinaryIO

import numpy as np
from PIL import Image

from app import config
from app.models import FaceRef

SAFE_ID = re.compile(r"[a-z0-9]{1,40}")
SAFE_PICTURE = re.compile(r"[a-z0-9-]{1,60}\.jpg")
SUFFIXES = {".jpg", ".png"}


class Storage:
    """Keeps each album in its own folder. Originals are written once and never changed."""

    def __init__(self, root: Path | None = None) -> None:
        self.root = (root or config.settings.data_dir) / "albums"

    def _path(self, album_id: str, *parts: str) -> Path:
        if not SAFE_ID.fullmatch(album_id):
            raise ValueError("Bad album ID")
        path = self.root.joinpath(album_id, *parts)
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    def save_upload(self, album_id: str, file: BinaryIO) -> None:
        with self.upload_path(album_id).open("wb") as target:
            shutil.copyfileobj(file, target)

    def save_photos_as_upload(self, album_id: str, photos: Iterable[tuple[str, BinaryIO]]) -> None:
        """Photos chosen one by one become the same kind of ZIP, so there is one way in."""
        with zipfile.ZipFile(self.upload_path(album_id), "w", zipfile.ZIP_STORED) as archive:
            for number, (name, file) in enumerate(photos, start=1):
                safe = PurePosixPath(name.replace("\\", "/")).name.lstrip(".") or "photo"
                if safe in archive.NameToInfo:
                    safe = f"{number}-{safe}"
                with archive.open(safe, "w", force_zip64=True) as target:
                    shutil.copyfileobj(file, target)

    def upload_path(self, album_id: str) -> Path:
        return self._path(album_id, "upload.zip")

    def save_original(self, album_id: str, photo_id: int, suffix: str, data: bytes) -> None:
        if suffix not in SUFFIXES:
            raise ValueError("Only JPG and PNG photos can be saved")
        path = self._path(album_id, "originals", f"{photo_id}{suffix}")
        temporary = path.with_name(path.name + ".tmp")
        temporary.write_bytes(data)
        try:
            os.link(temporary, path)  # fails if the original is already there
        except FileExistsError:
            if path.read_bytes() != data:
                raise
        finally:
            temporary.unlink()

    def original_path(self, album_id: str, photo_id: int) -> Path:
        for suffix in sorted(SUFFIXES):
            path = self._path(album_id, "originals", f"{photo_id}{suffix}")
            if path.exists():
                return path
        raise FileNotFoundError(f"No original for photo {photo_id}")

    def read_original(self, album_id: str, photo_id: int) -> Image.Image:
        return self._read(self.original_path(album_id, photo_id))

    def save_small(self, album_id: str, photo_id: int, image: Image.Image) -> None:
        buffer = BytesIO()
        image.convert("RGB").save(buffer, "JPEG", quality=config.SMALL_QUALITY)
        self._replace(self.small_path(album_id, photo_id), buffer.getvalue())

    def small_path(self, album_id: str, photo_id: int) -> Path:
        return self._path(album_id, "small", f"{photo_id}.jpg")

    def read_small(self, album_id: str, photo_id: int) -> Image.Image:
        return self._read(self.small_path(album_id, photo_id))

    def save_picture(self, album_id: str, name: str, data: bytes) -> None:
        self._replace(self.picture_path(album_id, name), data)

    def picture_path(self, album_id: str, name: str) -> Path:
        if not SAFE_PICTURE.fullmatch(name):
            raise ValueError("Bad picture name")
        return self._path(album_id, "reviews", name)

    def save_print(self, album_id: str, name: str, pages: Iterable[tuple[str, bytes]]) -> None:
        """Save the print pages as one ZIP. JPGs are already small, so they are only stored."""
        path = self.print_path(album_id, name)
        temporary = path.with_name(path.name + ".tmp")
        with zipfile.ZipFile(temporary, "w", zipfile.ZIP_STORED) as archive:
            for file_name, data in pages:
                archive.writestr(file_name, data)
        temporary.replace(path)

    def print_path(self, album_id: str, name: str) -> Path:
        return self._path(album_id, "prints", f"{name}.zip")

    def save_embeddings(self, album_id: str, ids: list[int], vectors: np.ndarray) -> None:
        self._save_numbers(self._path(album_id, "embeddings.npz"), ids, vectors)

    def read_embeddings(self, album_id: str) -> tuple[list[int], np.ndarray] | None:
        saved = self._read_numbers(self._path(album_id, "embeddings.npz"))
        return ([int(i) for i in saved[0]], saved[1]) if saved else None

    def save_face_numbers(self, album_id: str, refs: list[FaceRef], numbers: np.ndarray) -> None:
        """Kept apart from the photo embeddings. The two must never be compared."""
        ids = [(ref.photo_id, ref.face) for ref in refs]
        self._save_numbers(self._path(album_id, "faces.npz"), ids, numbers)

    def read_face_numbers(self, album_id: str) -> tuple[list[FaceRef], np.ndarray] | None:
        saved = self._read_numbers(self._path(album_id, "faces.npz"))
        if saved is None:
            return None
        return [FaceRef(photo_id=int(photo), face=int(face)) for photo, face in saved[0]], saved[1]

    def _save_numbers(self, path: Path, ids: list, vectors: np.ndarray) -> None:
        buffer = BytesIO()
        np.savez(buffer, ids=np.array(ids, dtype=np.int64), vectors=vectors)
        self._replace(path, buffer.getvalue())

    @staticmethod
    def _read_numbers(path: Path) -> tuple[np.ndarray, np.ndarray] | None:
        if not path.exists():
            return None
        with np.load(path, allow_pickle=False) as saved:
            return saved["ids"], saved["vectors"]

    @staticmethod
    def _read(path: Path) -> Image.Image:
        with Image.open(path) as image:
            image.load()
            return image

    @staticmethod
    def _replace(path: Path, data: bytes) -> None:
        """Write to a temporary file first, so a crash never leaves half a file."""
        temporary = path.with_name(path.name + ".tmp")
        temporary.write_bytes(data)
        temporary.replace(path)
