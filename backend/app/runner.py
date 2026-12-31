"""Pipeline runner: runs each step in order, saves it, and continues after a restart."""

import logging
from collections.abc import Callable

import numpy as np

from app.database import Database
from app.models import Photo
from app.steps.ceremony import decide_ceremonies, score_ceremonies
from app.steps.clean import clean_photos
from app.steps.embed import Embedder
from app.steps.repeats import find_repeats
from app.storage import Storage

log = logging.getLogger(__name__)

CEREMONY_FIELDS = {
    "ceremony",
    "ceremony_score",
    "ceremony_source",
    "ceremony_scores",
    "needs_review",
}
REPEAT_FIELDS = {"repeat_group", "is_spare"}


class Runner:
    def __init__(
        self, database: Database, storage: Storage, load_embedder: Callable[[], Embedder]
    ) -> None:
        self.database = database
        self.storage = storage
        self.load_embedder = load_embedder
        self.steps: dict[str, Callable[[str], None]] = {
            "clean": self._clean,
            "embed": self._embed,
            "ceremony": self._ceremony,
            "repeats": self._repeats,
        }

    def run(self, album_id: str) -> None:
        """Run the steps that are not done yet."""
        status = self.database.status(album_id)
        if status is None:
            return
        for name, step in self.steps.items():
            if name in status.done_steps:
                continue
            self.database.set_state(album_id, "running", step=name)
            try:
                step(album_id)
            except Exception:
                log.exception("Album %s stopped at step %s", album_id, name)
                message = f"Something went wrong in the step '{name}'. Please try again."
                self.database.set_state(album_id, "failed", step=name, error=message)
                return
            self.database.mark_done(album_id, name)
        self.database.set_state(album_id, "ready")

    def restart_from(self, album_id: str, step: str) -> None:
        names = list(self.steps)
        self.database.forget_steps(album_id, names[names.index(step) :])
        self.database.set_state(album_id, "running", step=step)

    def _clean(self, album_id: str) -> None:
        photos, skipped = clean_photos(album_id, self.storage)
        chosen = {
            (old.id, old.file_name): old.ceremony
            for old in self.database.photos(album_id)
            if old.ceremony_source == "user"
        }
        for photo in photos:
            if ceremony := chosen.get((photo.id, photo.file_name)):
                photo.ceremony, photo.ceremony_source = ceremony, "user"
        self.database.replace_photos(album_id, photos)
        self.database.set_skipped(album_id, skipped)

    def _embed(self, album_id: str) -> None:
        ids = [photo.id for photo in self.database.photos(album_id)]
        saved = self.storage.read_embeddings(album_id)
        if saved and saved[0] == ids:
            return
        images = (self.storage.read_small(album_id, photo_id) for photo_id in ids)
        self.storage.save_embeddings(album_id, ids, self.load_embedder().images(images))

    def _ceremony(self, album_id: str) -> None:
        photos, vectors = self._photos_and_vectors(album_id)
        scores = score_ceremonies(vectors, self.load_embedder())
        scored = [
            photo.model_copy(update={"ceremony_scores": found})
            for photo, found in zip(photos, scores, strict=True)
        ]
        self._save(album_id, decide_ceremonies(scored), CEREMONY_FIELDS)

    def _repeats(self, album_id: str) -> None:
        photos, vectors = self._photos_and_vectors(album_id)
        self._save(album_id, find_repeats(photos, vectors), REPEAT_FIELDS)

    def _photos_and_vectors(self, album_id: str) -> tuple[list[Photo], np.ndarray]:
        photos = self.database.photos(album_id)
        saved = self.storage.read_embeddings(album_id)
        if saved is None or saved[0] != [photo.id for photo in photos]:
            raise RuntimeError("The saved embeddings do not match the photos")
        return photos, saved[1]

    def _save(self, album_id: str, photos: list[Photo], fields: set[str]) -> None:
        for photo in photos:
            self.database.update_photo(album_id, photo.id, photo.model_dump(include=fields))
