"""Step 3. Which ceremony is it? Compare with descriptions, then use time if unsure."""

from datetime import timedelta

import numpy as np

from app import config
from app.models import Ceremony, Photo
from app.steps.embed import Embedder


def score_ceremonies(vectors: np.ndarray, embedder: Embedder) -> list[dict[Ceremony, float]]:
    """Scores for each photo, adding up to 1."""
    names, averages = [], []
    for name, descriptions in config.CEREMONY_DESCRIPTIONS.items():
        average = embedder.texts(descriptions).mean(axis=0)
        names.append(Ceremony(name))
        averages.append(average / np.linalg.norm(average))
    raw = config.CLIP_SCALE * vectors @ np.stack(averages).T
    raw = np.exp(raw - raw.max(axis=1, keepdims=True))
    scores = raw / raw.sum(axis=1, keepdims=True)
    return [dict(zip(names, map(float, row), strict=True)) for row in scores]


def is_confident(photo: Photo) -> bool:
    if photo.ceremony_source == "user":
        return True
    first, second = sorted(photo.ceremony_scores.values(), reverse=True)[:2]
    return first - second >= config.UNSURE_MARGIN


def best_guess(photo: Photo) -> Ceremony:
    if photo.ceremony_source == "user" and photo.ceremony:
        return photo.ceremony
    return max(photo.ceremony_scores, key=photo.ceremony_scores.__getitem__)


def from_neighbours(position: int, photos: list[Photo]) -> Ceremony | None:
    """The ceremony of confident photos taken around the same time, if there is one."""
    photo = photos[position]
    if photo.taken_at:
        limit = timedelta(minutes=config.NEIGHBOUR_MINUTES)
        near = [
            (abs(other.taken_at - photo.taken_at), other.id, best_guess(other))
            for other in photos
            if other.id != photo.id and other.taken_at and is_confident(other)
        ]
        near = [item for item in near if item[0] <= limit]
        return min(near)[2] if near else None

    if 0 < position < len(photos) - 1:
        before, after = photos[position - 1], photos[position + 1]
        if is_confident(before) and is_confident(after) and best_guess(before) == best_guess(after):
            return best_guess(before)
    return None


def decide_ceremonies(photos: list[Photo], use_time: bool = True) -> list[Photo]:
    """Photos must be in file order and have ceremony_scores. A user's choice always wins."""
    decided = []
    for position, photo in enumerate(photos):
        if photo.ceremony_source == "user":
            decided.append(photo)
            continue
        ceremony, source, sure = best_guess(photo), "clip", is_confident(photo)
        if not sure and use_time and (found := from_neighbours(position, photos)):
            ceremony, source, sure = found, "time", True
        changes = {
            "ceremony": ceremony,
            "ceremony_score": photo.ceremony_scores[ceremony],
            "ceremony_source": source,
            "needs_review": not sure,
        }
        decided.append(photo.model_copy(update=changes))
    return decided
