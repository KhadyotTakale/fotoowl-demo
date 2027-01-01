"""API endpoints."""

import logging
import tempfile
import uuid
import zipfile
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Annotated, BinaryIO, Literal

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import Response, StreamingResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel

from app import config
from app.ai_client import AiClient, Asker, ask_gemini, ask_groq
from app.chat import ChatEditor
from app.checks import BadZip, check_zip, explain_no_photos
from app.database import Database
from app.jobs import BUILD, PRINT, REVIEW, STEPS, CeleryJobs, Jobs
from app.models import (
    ActionRequest,
    Album,
    AlbumCard,
    AlbumCreated,
    AlbumStatus,
    CeremonyChange,
    ChatAnswer,
    ChatMessage,
    Credit,
    FaceRef,
    Look,
    NewName,
    Person,
    Photo,
    Sample,
    SoftPhoto,
)
from app.steps.embed import Embedder, load_clip
from app.steps.faces import crop_face
from app.steps.people import name_person, remove_face
from app.steps.printing import find_soft_photos
from app.storage import Storage, zip_photos
from app.watch import Watch, set_up_logs

log = logging.getLogger(__name__)

# A photo never changes, so the browser may keep it. Nobody in between may.
KEEP = {"Cache-Control": "private, max-age=86400"}
JPG = "image/jpeg"


class Health(BaseModel):
    status: Literal["ok"] = "ok"


class Ready(BaseModel):
    """ "ok", or the kind of error, for each service."""

    database: str
    queue: str
    photos: str


def create_app(
    database: Database | None = None,
    storage: Storage | None = None,
    jobs: Jobs | None = None,
    load_embedder: Callable[[], Embedder] = load_clip,
    askers: tuple[Asker, Asker] = (ask_groq, ask_gemini),
    data_dir: Path | None = None,
) -> FastAPI:
    database = database or Database()
    storage = storage or Storage()
    jobs = jobs or CeleryJobs()
    chat = ChatEditor(database, load_embedder, AiClient(database, *askers))

    app = FastAPI(title="AI Wedding Album Maker")
    app.state.jobs = jobs
    app.add_middleware(Watch)

    def find_album(album_id: str) -> AlbumStatus:
        status = database.status(album_id)
        if status is None:
            raise HTTPException(404, "Album not found")
        return status

    @app.get("/health")
    def health() -> Health:
        """Tell the frontend that the backend is running."""
        return Health()

    @app.get("/health/ready")
    def ready(response: Response) -> Ready:
        """Can the app reach everything it needs?"""
        found = {}
        for name, service in (("database", database), ("queue", jobs), ("photos", storage)):
            try:
                service.check()
                found[name] = "ok"
            except Exception as error:
                found[name] = type(error).__name__
                response.status_code = 503
        return Ready(**found)

    @app.get("/metrics")
    def metrics() -> Response:
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    @app.get("/albums")
    def list_albums() -> list[AlbumCard]:
        """The user's newest albums, so nobody needs to remember an address."""
        return database.recent_albums(config.RECENT_ALBUMS)

    @app.post("/albums", status_code=202)
    def create_album(file: Annotated[list[UploadFile], File()]) -> AlbumCreated:
        """Takes one ZIP, or the photos themselves."""
        photos = [
            item for item in file if (item.filename or "").lower().endswith(config.PHOTO_ENDINGS)
        ]
        names = [item.filename or "" for item in file]
        if not photos and not names[0].lower().endswith(".zip"):
            raise HTTPException(400, explain_no_photos(names))
        if len(file) > 1 and len(photos) < len(file):
            others = [name for name in names if not name.lower().endswith(config.PHOTO_ENDINGS)]
            heic = "HEIC" in explain_no_photos(others)
            wanted = "Choose one ZIP, or only JPG and PNG photos."
            raise HTTPException(400, explain_no_photos(others) if heic else wanted)
        if not photos:
            return start_album(file[0].file)
        with tempfile.TemporaryFile() as archive:
            zip_photos(archive, ((item.filename or "photo.jpg", item.file) for item in photos))
            return start_album(archive)

    def start_album(archive: BinaryIO, credit: Credit | None = None) -> AlbumCreated:
        try:
            check_zip(archive)
        except BadZip as problem:
            raise HTTPException(400, str(problem)) from problem
        album_id = uuid.uuid4().hex[:12]
        storage.save_upload(album_id, archive)
        database.create_album(album_id, credit)
        send(album_id, None)
        return AlbumCreated(album_id=album_id)

    def send(album_id: str, step: str | None) -> None:
        """Give the work to a worker. If that fails, the album must not wait forever."""
        try:
            jobs.send(album_id, step)
        except Exception as error:
            log.exception("The job could not be sent")
            message = "The work could not be started. Please try again."
            state = "ready" if step in (REVIEW, PRINT) else "failed"
            database.set_state(album_id, state, step if state == "failed" else None, message)
            raise HTTPException(503, message) from error

    def start(album_id: str, step: str, forget: Iterable[str] = ()) -> AlbumStatus:
        if not database.start(album_id, step, forget):
            raise HTTPException(409, "This album is still being processed")
        send(album_id, step)
        return find_album(album_id)

    sample_file = (data_dir or config.settings.data_dir) / config.SAMPLE_FILE
    sample_credit = Credit(**config.SAMPLE_CREDIT)

    @app.get("/sample")
    def sample() -> Sample:
        """The sample wedding, if its photos are on this computer."""
        if not sample_file.exists():
            return Sample(photos=0, credit=sample_credit)
        with zipfile.ZipFile(sample_file) as archive:
            photos = len(archive.namelist())
        return Sample(photos=photos, credit=sample_credit, album_id=database.finished_sample())

    @app.post("/sample", status_code=202)
    def create_sample_album() -> AlbumCreated:
        if not sample_file.exists():
            raise HTTPException(404, "The sample photos are not on this computer")
        with sample_file.open("rb") as file:
            return start_album(file, sample_credit)

    @app.get("/albums/{album_id}/status")
    def album_status(album_id: str) -> AlbumStatus:
        return find_album(album_id)

    @app.post("/albums/{album_id}/rerun", status_code=202)
    def rerun(album_id: str, from_step: str | None = None) -> AlbumStatus:
        """Try a failed album again, or repeat the work from one step."""
        status = find_album(album_id)
        if from_step is None and status.step == BUILD:
            return build(album_id)
        step = from_step or status.step or STEPS[-1]
        if step not in STEPS:
            raise HTTPException(422, f"Unknown step. Choose from: {', '.join(STEPS)}")
        return start(album_id, step, forget=STEPS[STEPS.index(step) :])

    @app.get("/albums/{album_id}/photos")
    def list_photos(album_id: str) -> list[Photo]:
        find_album(album_id)
        return database.photos(album_id)

    @app.get("/albums/{album_id}/photos/{photo_id}/image")
    def photo_image(album_id: str, photo_id: int) -> Response:
        find_album(album_id)
        try:
            return Response(storage.small_file(album_id, photo_id), media_type=JPG, headers=KEEP)
        except FileNotFoundError as error:
            raise HTTPException(404, "Photo not found") from error

    @app.get("/albums/{album_id}/photos/{photo_id}/original")
    def original_photo(album_id: str, photo_id: int) -> Response:
        """Used only for print."""
        find_album(album_id)
        try:
            data, kind = storage.original_file(album_id, photo_id)
        except FileNotFoundError as error:
            raise HTTPException(404, "Photo not found") from error
        return Response(data, media_type=kind, headers=KEEP)

    @app.get("/albums/{album_id}/photos/{photo_id}/faces/{face}")
    def face_image(album_id: str, photo_id: int, face: int) -> Response:
        find_album(album_id)
        photo = next((item for item in database.photos(album_id) if item.id == photo_id), None)
        if photo is None or not 0 <= face < len(photo.faces):
            raise HTTPException(404, "Face not found")
        picture = crop_face(storage.read_small(album_id, photo_id), photo.faces[face])
        return Response(picture, media_type=JPG)

    def change_people(
        album_id: str, change: Callable[[list[Person]], list[Person]]
    ) -> list[Person]:
        if find_album(album_id).state == "running":
            raise HTTPException(409, "This album is still being processed")
        try:
            people = database.change_people(album_id, change)
        except KeyError as error:
            raise HTTPException(404, "Person or face not found") from error
        database.set_outdated(album_id, True)
        return people

    @app.get("/albums/{album_id}/people")
    def list_people(album_id: str) -> list[Person]:
        find_album(album_id)
        return database.people(album_id)

    @app.patch("/albums/{album_id}/people/{person_id}")
    def name_group(album_id: str, person_id: int, change: NewName) -> list[Person]:
        """Name a group. Giving two groups the same name joins them."""
        return change_people(album_id, lambda old: name_person(old, person_id, change.name))

    @app.delete("/albums/{album_id}/people/{person_id}/faces/{photo_id}/{face}")
    def remove_wrong_face(album_id: str, person_id: int, photo_id: int, face: int) -> list[Person]:
        wrong = FaceRef(photo_id=photo_id, face=face)
        return change_people(album_id, lambda old: remove_face(old, person_id, wrong))

    @app.patch("/albums/{album_id}/photos/{photo_id}")
    def correct_ceremony(album_id: str, photo_id: int, change: CeremonyChange) -> Photo:
        find_album(album_id)
        changes = {
            "ceremony": change.ceremony,
            "ceremony_source": "user",
            "needs_review": False,
        }
        try:
            photo = database.update_photo(album_id, photo_id, changes)
        except KeyError as error:
            raise HTTPException(404, "Photo not found") from error
        database.set_outdated(album_id, True)
        return photo

    @app.post("/albums/{album_id}/build", status_code=202)
    def build(album_id: str) -> AlbumStatus:
        """Plan and lay out the album."""
        status = find_album(album_id)
        if status.state != "running" and len(status.done_steps) < len(STEPS):
            raise HTTPException(409, "The photos are not sorted yet")
        return start(album_id, BUILD)

    def finished_album(album_id: str) -> Album:
        """The album, if it is made and nothing is changing it right now."""
        if find_album(album_id).state == "running":
            raise HTTPException(409, "This album is still being processed")
        return latest_album(album_id)

    @app.post("/albums/{album_id}/review", status_code=202)
    def review(album_id: str) -> AlbumStatus:
        """Let the art director improve the album."""
        finished_album(album_id)
        return start(album_id, REVIEW)

    @app.post("/albums/{album_id}/print", status_code=202)
    def print_album(album_id: str) -> AlbumStatus:
        """Make the print JPGs. Pages that were printed before are not made again."""
        album = finished_album(album_id)
        if storage.has_print(album_id, album.fingerprint()):
            return find_album(album_id)
        return start(album_id, PRINT)

    @app.get("/albums/{album_id}/print")
    def print_files(album_id: str) -> StreamingResponse:
        name = latest_album(album_id).fingerprint()
        if not storage.has_print(album_id, name):
            raise HTTPException(404, "Make the print files first")
        headers = {"Content-Disposition": 'attachment; filename="album-print.zip"'}
        file = storage.stream_print(album_id, name)
        return StreamingResponse(file, media_type="application/zip", headers=headers)

    @app.get("/albums/{album_id}/print/soft-photos")
    def soft_photos(album_id: str) -> list[SoftPhoto]:
        """Photos that may look soft in print, because they are too small for their place."""
        return find_soft_photos(latest_album(album_id), storage)

    @app.get("/albums/{album_id}/reviews")
    def list_reviews(album_id: str) -> list[Look]:
        find_album(album_id)
        return database.reviews(album_id)

    @app.get("/albums/{album_id}/reviews/{name}")
    def review_picture(album_id: str, name: str) -> Response:
        find_album(album_id)
        try:
            return Response(storage.picture_file(album_id, name), media_type=JPG, headers=KEEP)
        except (ValueError, FileNotFoundError) as error:
            raise HTTPException(404, "Picture not found") from error

    @app.post("/albums/{album_id}/chat")
    def change_by_typing(album_id: str, message: ChatMessage) -> ChatAnswer:
        finished_album(album_id)
        return chat.answer(album_id, message)

    @app.post("/albums/{album_id}/change")
    def change_by_clicking(album_id: str, request: ActionRequest) -> ChatAnswer:
        finished_album(album_id)
        return chat.change(album_id, request)

    @app.post("/albums/{album_id}/undo")
    def undo(album_id: str) -> Album:
        finished_album(album_id)
        if not database.undo(album_id):
            raise HTTPException(409, "There is nothing to undo")
        return latest_album(album_id)

    @app.get("/albums/{album_id}")
    def latest_album(album_id: str) -> Album:
        find_album(album_id)
        album = database.latest_album(album_id)
        if album is None:
            raise HTTPException(404, "This album is not made yet")
        return album

    return app


set_up_logs()
app = create_app()
