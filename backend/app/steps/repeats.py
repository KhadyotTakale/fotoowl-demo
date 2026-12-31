"""Step 4. Find almost identical photos and keep the sharpest one."""

import numpy as np

from app import config
from app.models import Photo


def are_repeats(first: Photo, second: Photo, similarity: float, places_apart: int) -> bool:
    if (first.width >= first.height) != (second.width >= second.height):
        return False  # a tall and a wide version are both useful on a page
    if first.taken_at and second.taken_at:
        seconds = abs((first.taken_at - second.taken_at).total_seconds())
        return similarity >= config.REPEAT_SIMILARITY and seconds <= config.REPEAT_SECONDS
    return (
        similarity >= config.REPEAT_SIMILARITY_NO_TIME
        and places_apart <= config.REPEAT_PLACES_NO_TIME
    )


def find_repeats(photos: list[Photo], vectors: np.ndarray) -> list[Photo]:
    """Photos and vectors are in file order. Repeats in a row join into one group."""
    similarity = vectors @ vectors.T
    group = list(range(len(photos)))
    for i, first in enumerate(photos):
        for j in range(i + 1, len(photos)):
            if are_repeats(first, photos[j], float(similarity[i, j]), j - i):
                old, new = group[j], group[i]
                group = [new if value == old else value for value in group]

    result = []
    for i, photo in enumerate(photos):
        members = [photos[j] for j in range(len(photos)) if group[j] == group[i]]
        sharpest = max(members, key=lambda item: (item.sharpness or 0, -item.id))
        changes = {
            "repeat_group": min(item.id for item in members) if len(members) > 1 else None,
            "is_spare": photo.id != sharpest.id,
        }
        result.append(photo.model_copy(update=changes))
    return result
