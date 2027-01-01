"""Step 1. Turn a ZIP into upright photos with a small copy, a time and a sharpness."""

import colorsys
import zipfile
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import datetime
from io import BytesIO
from pathlib import PurePosixPath

import cv2
import numpy as np
from PIL import Image, ImageOps

from app import config
from app.checks import is_hidden
from app.models import Photo, SkippedFile
from app.storage import Storage

EXIF_IFD = 0x8769
DATE_TIME_ORIGINAL = 0x9003
SUFFIXES = {"JPEG": ".jpg", "PNG": ".png"}


class BadPhoto(ValueError):
    pass


class NoPhotos(ValueError):
    """Nothing in the upload can be used. The message is shown to the user."""


def read_time(image: Image.Image) -> datetime | None:
    text = image.getexif().get_ifd(EXIF_IFD).get(DATE_TIME_ORIGINAL)
    try:
        return datetime.strptime(str(text).strip("\0 "), "%Y:%m:%d %H:%M:%S")
    except ValueError:
        return None


def measure_sharpness(image: Image.Image) -> float:
    grey = np.asarray(image.convert("L"))
    return float(cv2.Laplacian(grey, cv2.CV_64F).var())


def main_colour(image: Image.Image) -> str:
    """A strong colour from the photo, dark enough to read on white paper."""
    pixels = np.asarray(image.convert("RGB").resize((48, 48)), dtype=float).reshape(-1, 3) / 255
    hsv = np.array([colorsys.rgb_to_hsv(*pixel) for pixel in pixels])
    weight = hsv[:, 1] * hsv[:, 2]
    bins = (hsv[:, 0] * 12).astype(int) % 12
    strongest = np.bincount(bins, weights=weight, minlength=12).argmax()
    chosen = bins == strongest
    hue = float(np.median(hsv[chosen, 0]))
    saturation = float(np.clip(np.median(hsv[chosen, 1]), 0.35, 0.8))
    red, green, blue = (round(255 * part) for part in colorsys.hsv_to_rgb(hue, saturation, 0.42))
    return f"#{red:02x}{green:02x}{blue:02x}"


def open_photo(data: bytes) -> tuple[str, datetime | None, Image.Image]:
    """Check one file and return its suffix, its time and a small upright copy."""
    try:
        with Image.open(BytesIO(data), formats=list(SUFFIXES)) as image:
            if image.width * image.height > config.MAX_PIXELS:
                raise BadPhoto("The photo is too large")
            suffix, taken_at = SUFFIXES[image.format or ""], read_time(image)
            small = ImageOps.exif_transpose(image).convert("RGB")
    except BadPhoto:
        raise
    except Image.UnidentifiedImageError as error:
        raise BadPhoto("Not a JPG or PNG photo") from error
    except Exception as error:  # Pillow raises many kinds of errors for broken files
        raise BadPhoto("The photo is broken") from error
    small.thumbnail((config.SMALL_SIZE, config.SMALL_SIZE), Image.Resampling.LANCZOS)
    return suffix, taken_at, small


def clean_photos(album_id: str, storage: Storage) -> tuple[list[Photo], list[SkippedFile]]:
    photos: list[Photo] = []
    skipped: list[SkippedFile] = []
    saving: list[Future] = []
    with (
        ThreadPoolExecutor(config.SAVE_AT_ONCE) as savers,
        storage.open_upload(album_id) as file,
        zipfile.ZipFile(file) as archive,
    ):
        names = [item.filename for item in archive.infolist() if not item.is_dir()]
        for name in sorted(name for name in names if not is_hidden(name)):
            file_name = PurePosixPath(name).name
            try:
                data = archive.read(name)
                suffix, taken_at, small = open_photo(data)
            except BadPhoto as reason:
                skipped.append(SkippedFile(file_name=file_name, reason=str(reason)))
                continue
            except (zipfile.BadZipFile, RuntimeError, NotImplementedError, OSError):
                skipped.append(SkippedFile(file_name=file_name, reason="Cannot be unpacked"))
                continue
            photo_id = len(photos) + 1
            # Saving is waiting for the network, so the next photo does not wait for it.
            saving += [
                savers.submit(storage.save_original, album_id, photo_id, suffix, data),
                savers.submit(storage.save_small, album_id, photo_id, small),
            ]
            photos.append(
                Photo(
                    id=photo_id,
                    file_name=file_name,
                    taken_at=taken_at,
                    width=small.width,
                    height=small.height,
                    sharpness=measure_sharpness(small),
                    colour=main_colour(small),
                )
            )
    for saved in saving:
        saved.result()  # an error while saving stops the step
    if not photos:
        raise NoPhotos("None of these photos could be opened. They may be broken.")
    return photos, skipped
