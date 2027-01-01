"""Pipeline runner: runs each step in order, saves it, and continues after a restart."""

import hashlib
import logging
from collections.abc import Callable, Iterator

import numpy as np

from app.ai_client import AiClient
from app.database import Database
from app.jobs import BUILD, PRINT, REVIEW, STEPS
from app.models import Album, FaceRef, Look, Photo
from app.steps.art_director import improve_page
from app.steps.ceremony import decide_ceremonies, score_ceremonies
from app.steps.clean import NoPhotos, clean_photos
from app.steps.embed import Embedder
from app.steps.faces import FaceFinder
from app.steps.layout import make_page
from app.steps.people import group_faces, names_in_photos, still_fits
from app.steps.picture import OpenCamera
from app.steps.printing import for_print
from app.steps.repeats import find_repeats
from app.steps.story import plan_story
from app.storage import Storage
from app.watch import about, measured_step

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
        self,
        database: Database,
        storage: Storage,
        load_embedder: Callable[[], Embedder],
        find_faces: FaceFinder,
        ai: AiClient,
        open_camera: OpenCamera,
    ) -> None:
        self.database = database
        self.storage = storage
        self.load_embedder = load_embedder
        self.find_faces = find_faces
        self.ai = ai
        self.open_camera = open_camera
        self.steps: dict[str, Callable[[str], None]] = {
            "clean": self._clean,
            "embed": self._embed,
            "ceremony": self._ceremony,
            "repeats": self._repeats,
            "faces": self._faces,
            "people": self._people,
        }
        assert tuple(self.steps) == STEPS
        self.jobs: dict[str, Callable[[str], None]] = {
            BUILD: self.build,
            REVIEW: self.review,
            PRINT: self.print_pages,
        }

    def run(self, album_id: str) -> None:
        """Run what is not done yet. A job that is sent twice does nothing the second time."""
        with about(album_id=album_id), self.database.one_at_a_time("work", album_id):
            self._run(album_id)

    def _run(self, album_id: str) -> None:
        status = self.database.status(album_id)
        if status is None or status.state != "running":
            return
        if status.step in self.jobs:  # the app was stopped during this job
            self.jobs[status.step](album_id)
            return
        for name, step in self.steps.items():
            if name in status.done_steps:
                continue
            self.database.set_state(album_id, "running", step=name)
            try:
                with measured_step(name):
                    step(album_id)
            except NoPhotos as reason:
                self.database.set_state(album_id, "failed", step=name, error=str(reason))
                return
            except Exception:
                log.exception("Album %s stopped at step %s", album_id, name)
                message = f"Something went wrong in the step '{name}'. Please try again."
                self.database.set_state(album_id, "failed", step=name, error=message)
                return
            self.database.mark_done(album_id, name)
        self.database.set_state(album_id, "ready")

    def build(self, album_id: str) -> None:
        """Plan the story and lay out the pages. On failure the last good album stays."""
        self.database.set_state(album_id, "running", step=BUILD)
        outdated = self.database.status(album_id).outdated
        self.database.set_outdated(album_id, False)  # a correction from now on counts again
        try:
            with measured_step(BUILD):
                self.database.add_version(self._make_album(album_id))
            self.database.replace_reviews(album_id, [], None)  # they were about the old pages
        except Exception:
            log.exception("Album %s could not be built", album_id)
            message = "The album could not be made. Please try again."
            if outdated:
                self.database.set_outdated(album_id, True)
            self.database.set_state(album_id, "failed", step=BUILD, error=message)
            return
        self.database.set_state(album_id, "ready")

    def review(self, album_id: str) -> None:
        """Let the art director improve every page."""

        def work(album: Album) -> None:
            better, looks = self._improve(album)
            if not looks:
                raise RuntimeError("No page could be reviewed")
            if better != album:
                better = self.database.add_version(better)
            self.database.replace_reviews(album_id, looks, better.version)

        failed = "The art director could not be reached. Your album is unchanged."
        self._work_on_album(album_id, REVIEW, work, failed)

    def print_pages(self, album_id: str) -> None:
        """Make one JPG for each page, at full print size."""

        def work(album: Album) -> None:
            with self.open_camera(album_id, True) as photograph:

                def pages() -> Iterator[tuple[str, bytes]]:
                    for page in album.pages:
                        self._show_page(album, page.page)
                        yield f"page-{page.page:02}.jpg", for_print(photograph(page))

                self.storage.save_print(album_id, album.fingerprint(), pages())

        failed = "The print files could not be made. Please try again."
        self._work_on_album(album_id, PRINT, work, failed)

    def _work_on_album(
        self, album_id: str, step: str, work: Callable[[Album], None], failed: str
    ) -> None:
        """Do extra work on a finished album. On failure the album stays ready, with a message."""
        self.database.set_state(album_id, "running", step=step)
        try:
            with measured_step(step):
                work(self.database.latest_album(album_id))
        except Exception:
            log.exception("Album %s: %s failed", album_id, step)
            self.database.set_state(album_id, "ready", error=failed)
            return
        finally:
            self.database.set_progress(album_id, None)
        self.database.set_state(album_id, "ready")

    def _show_page(self, album: Album, number: int) -> None:
        progress = f"Page {number} of {len(album.pages)}"
        self.database.set_progress(album.album_id, progress)

    def _improve(self, album: Album) -> tuple[Album, list[Look]]:
        album_id = album.album_id
        all_looks: list[Look] = []
        photos, vectors = self._photos_and_vectors(album_id)
        place = {photo.id: number for number, photo in enumerate(photos)}
        names = names_in_photos(self.database.people(album_id))

        def likeness(first: int, second: int) -> float:
            return float(vectors[place[first]] @ vectors[place[second]])

        with self.open_camera(album_id, False) as photograph:
            for page in album.pages:
                self._show_page(album, page.page)

                def save(number: int, look: int, picture: bytes) -> str:
                    mark = hashlib.sha256(picture).hexdigest()[:12]
                    name = f"page-{number}-look-{look}-{mark}.jpg"
                    self.storage.save_picture(album_id, name, picture)
                    return name

                album, looks = improve_page(
                    album, page.page, photos, self.ai, photograph, save, names, likeness
                )
                all_looks += looks
        return album, all_looks

    def _make_album(self, album_id: str) -> Album:
        photos = self.database.photos(album_id)
        by_id = {photo.id: photo for photo in photos}
        names = names_in_photos(self.database.people(album_id))
        plan, by_ai = plan_story(photos, self.ai, names)
        pages, last_template = [], None
        for number, planned in enumerate(plan.pages, start=1):
            chosen = [by_id[photo_id] for photo_id in planned.photos]
            page = make_page(number, planned.ceremony, planned.title, chosen, avoid=last_template)
            pages.append(page)
            last_template = page.template
        return Album(album_id=album_id, planned_by="ai" if by_ai else "rules", pages=pages)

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
        saved = self.database.embeddings(album_id)
        if saved and saved[0] == ids:
            return
        images = (self.storage.read_small(album_id, photo_id) for photo_id in ids)
        self.database.save_embeddings(album_id, ids, self.load_embedder().images(images))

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

    def _faces(self, album_id: str) -> None:
        refs: list[FaceRef] = []
        numbers: list[np.ndarray] = []
        for photo in self.database.photos(album_id):
            faces = self.find_faces(self.storage.read_small(album_id, photo.id))
            boxes = [face.box for face in faces]
            self.database.update_photo(album_id, photo.id, {"faces": boxes})
            for place, face in enumerate(faces):
                if face.numbers is not None:
                    refs.append(FaceRef(photo_id=photo.id, face=place))
                    numbers.append(face.numbers)
        self.database.save_face_numbers(album_id, refs, np.array(numbers))

    def _people(self, album_id: str) -> None:
        refs, numbers = self.database.face_numbers(album_id)
        self.database.change_people(
            album_id, lambda old: old if still_fits(old, refs) else group_faces(refs, numbers)
        )

    def _photos_and_vectors(self, album_id: str) -> tuple[list[Photo], np.ndarray]:
        photos = self.database.photos(album_id)
        saved = self.database.embeddings(album_id)
        if saved is None or saved[0] != [photo.id for photo in photos]:
            raise RuntimeError("The saved embeddings do not match the photos")
        return photos, saved[1]

    def _save(self, album_id: str, photos: list[Photo], fields: set[str]) -> None:
        for photo in photos:
            self.database.update_photo(album_id, photo.id, photo.model_dump(include=fields))
