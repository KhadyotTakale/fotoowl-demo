"""Small stand-ins, so tests never load a real AI model."""

import zipfile
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from io import BytesIO

import numpy as np
from PIL import Image

from app import config
from app.jobs import PHOTO_QUEUE, REVIEW_QUEUE, queue_for
from app.models import Ceremony, Photo
from app.runner import Runner
from app.tables import PHOTO_NUMBERS

NAMES = list(config.CEREMONY_DESCRIPTIONS)
COLOURS = {"haldi": (250, 200, 0), "mehndi": (0, 160, 60), "shaadi": (200, 0, 0)}


def numbers_of(name: str) -> np.ndarray:
    return np.eye(PHOTO_NUMBERS, dtype=np.float32)[NAMES.index(name)]


class ThreadJobs:
    """Does the work of both workers inside the test, so a test can use stand-ins for the AI."""

    def __init__(self, runner: Runner) -> None:
        self.runner = runner
        self.queues = {name: ThreadPoolExecutor(1) for name in (PHOTO_QUEUE, REVIEW_QUEUE)}

    def send(self, album_id: str, step: str | None) -> None:
        self.queues[queue_for(step)].submit(self.runner.run, album_id)

    def check(self) -> None:
        pass

    def stop(self) -> None:
        for queue in self.queues.values():
            queue.shutdown(cancel_futures=True)


class FakeEmbedder:
    """Knows a ceremony by its colour. Counts how many photos it was asked about."""

    def __init__(self) -> None:
        self.photos_seen = 0

    def images(self, images: Iterable[Image.Image]) -> np.ndarray:
        found = []
        for image in images:
            self.photos_seen += 1
            pixel = np.array(image.resize((1, 1)).getpixel((0, 0)))
            name = min(COLOURS, key=lambda key: np.abs(pixel - COLOURS[key]).sum())
            found.append(numbers_of(name))
        return np.array(found, dtype=np.float32)

    def texts(self, texts: list[str]) -> np.ndarray:
        name = next(key for key, value in config.CEREMONY_DESCRIPTIONS.items() if value == texts)
        return np.tile(numbers_of(name), (len(texts), 1))


def jpg(ceremony: str = "haldi", taken_at: str | None = None, size: tuple = (60, 40)) -> bytes:
    image = Image.new("RGB", size, COLOURS[ceremony])
    exif = image.getexif()
    if taken_at:
        exif.get_ifd(0x8769)[0x9003] = taken_at
    buffer = BytesIO()
    image.save(buffer, "JPEG", exif=exif)
    return buffer.getvalue()


def zip_of(files: dict[str, bytes]) -> bytes:
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return buffer.getvalue()


def photo(photo_id: int, time: str | None = None, sharpness: float = 1.0, **scores: float) -> Photo:
    rest = (1 - sum(scores.values())) / (len(Ceremony) - len(scores))
    return Photo(
        id=photo_id,
        file_name=f"{photo_id}.jpg",
        taken_at=datetime.fromisoformat(f"2026-02-10T{time}") if time else None,
        sharpness=sharpness,
        width=600,
        height=400,
        ceremony_scores={name: scores.get(name.value, rest) for name in Ceremony},
    )


def no_ai(model: str, system: str, question: str, image: bytes | None) -> str:
    raise ConnectionError("Tests never go online")
