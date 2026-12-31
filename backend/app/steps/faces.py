"""Step 5a. YuNet finds the faces. SFace turns each clear one into 128 numbers."""

from collections.abc import Callable
from io import BytesIO
from typing import NamedTuple

import cv2
import numpy as np
from PIL import Image

from app import config
from app.models import Box


class FoundFace(NamedTuple):
    box: Box
    numbers: np.ndarray | None = None  # None if the face is too small to compare


FaceFinder = Callable[[Image.Image], list[FoundFace]]


def find_faces(image: Image.Image) -> list[FoundFace]:
    pixels = cv2.cvtColor(np.asarray(image.convert("RGB")), cv2.COLOR_RGB2BGR)
    height, width = pixels.shape[:2]
    finder = cv2.FaceDetectorYN.create(
        str(config.YUNET_FILE), "", (width, height), config.FACE_CONFIDENCE
    )
    reader = cv2.FaceRecognizerSF.create(str(config.SFACE_FILE), "")
    found = finder.detect(pixels)[1]
    faces = []
    for row in found if found is not None else []:
        x, y, w, h = row[:4].tolist()
        if min(w, h) < config.MIN_FACE_SHARE * min(width, height):
            continue
        left, top = max(x, 0) / width, max(y, 0) / height
        right, bottom = min(x + w, width) / width, min(y + h, height) / height
        numbers = None
        if min(w, h) >= config.MIN_FACE_PIXELS:
            numbers = reader.feature(reader.alignCrop(pixels, row))[0].copy()
        faces.append(FoundFace(Box(x=left, y=top, w=right - left, h=bottom - top), numbers))
    return faces


def crop_face(image: Image.Image, box: Box) -> bytes:
    """A small square picture of one face, for the People screen."""
    side = max(box.w * image.width, box.h * image.height) * 1.4
    x = (box.x + box.w / 2) * image.width - side / 2
    y = (box.y + box.h / 2) * image.height - side / 2
    x = min(max(x, 0), max(image.width - side, 0))
    y = min(max(y, 0), max(image.height - side, 0))
    right, bottom = min(x + side, image.width), min(y + side, image.height)
    buffer = BytesIO()
    size = (config.FACE_PICTURE, config.FACE_PICTURE)
    image.crop((round(x), round(y), round(right), round(bottom))).resize(size).save(
        buffer, "JPEG", quality=config.SMALL_QUALITY
    )
    return buffer.getvalue()
