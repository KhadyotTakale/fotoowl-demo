"""Step 5a. YuNet finds where the faces are. It does not know who they are."""

from collections.abc import Callable

import cv2
import numpy as np
from PIL import Image

from app import config
from app.models import Box

FaceFinder = Callable[[Image.Image], list[Box]]


def find_faces(image: Image.Image) -> list[Box]:
    pixels = cv2.cvtColor(np.asarray(image.convert("RGB")), cv2.COLOR_RGB2BGR)
    height, width = pixels.shape[:2]
    finder = cv2.FaceDetectorYN.create(
        str(config.YUNET_FILE), "", (width, height), config.FACE_CONFIDENCE
    )
    found = finder.detect(pixels)[1]
    faces = []
    for x, y, w, h in found[:, :4].tolist() if found is not None else []:
        if min(w, h) < config.MIN_FACE_SHARE * min(width, height):
            continue
        left, top = max(x, 0) / width, max(y, 0) / height
        right, bottom = min(x + w, width) / width, min(y + h, height) / height
        faces.append(Box(x=left, y=top, w=right - left, h=bottom - top))
    return faces
