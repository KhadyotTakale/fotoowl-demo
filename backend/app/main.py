"""API endpoints."""

import shutil
import uuid
import zipfile
from collections.abc import AsyncIterator, Callable
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel

from app import config
from app.ai_client import AiClient, Asker, ask_gemini, ask_groq
from app.chat import ChatEditor
from app.checks import BadZip, check_zip, explain_no_photos
from app.database import Database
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
from app.runner import BUILD, PRINT, REVIEW, Runner
from app.steps.embed import Embedder, load_clip
from app.steps.faces import FaceFinder, crop_face, find_faces
from app.steps.people import name_person, remove_face
from app.steps.picture import OpenCamera, open_camera
from app.steps.printing import find_soft_photos
from app.storage import Storage


class Health(BaseModel):
    status: Literal["ok"] = "ok"


def create_app(
    data_dir: Path | None = None,
    load_embedder: Callable[[], Embedder] = load_clip,
    face_finder: FaceFinder = find_faces,
    askers: tuple[Asker, Asker] = (ask_groq, ask_gemini),
    camera: OpenCamera = open_camera,
) -> FastAPI:
    data_dir = data_dir or config.settings.data_dir
    database = Database(data_dir / "app.db")
    storage = Storage(data_dir)
    ai = AiClient(database, *askers)
    runner = Runner(database, storage, load_embedder, face_finder, ai, camera)
    chat = ChatEditor(database, storage, load_embedder, ai)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # One worker: two albums at once would fight over the Mac's memory.
        app.state.worker = ThreadPoolExecutor(max_workers=1)
        # The art director mostly waits for the online AI, so nobody else should wait for it.
        app.state.reviewer = ThreadPoolExecutor(max_workers=1)
        for album_id in database.unfinished_albums():
            worker_for(find_album(album_id).step).submit(runner.run, album_id)
        yield
        app.state.reviewer.shutdown(wait=False, cancel_futures=True)
        app.state.worker.shutdown(wait=False, cancel_futures=True)

    app = FastAPI(title="AI Wedding Album Maker", lifespan=lifespan)

    def worker_for(step: str | None) -> ThreadPoolExecutor:
        return app.state.reviewer if step == REVIEW else app.state.worker

    def find_album(album_id: str) -> AlbumStatus:
        status = database.status(album_id)
        if status is None:
            raise HTTPException(404, "Album not found")
        return status

    @app.get("/health")
    def health() -> Health:
        """Tell the frontend that the backend is running."""
        return Health()

    @app.get("/albums")
    def list_albums() -> list[AlbumCard]:
        """The user's newest albums, so nobody needs to remember an address."""
        return database.recent_albums(config.RECENT_ALBUMS)

    @app.post("/albums", status_code=202)
    def create_album(file: Annotated[list[UploadFile], File()]) -> AlbumCreated:
        """Takes one ZIP, or the photos themselves."""
        album_id = uuid.uuid4().hex[:12]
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
        if photos:
            named = ((item.filename or "photo.jpg", item.file) for item in photos)
            storage.save_photos_as_upload(album_id, named)
        else:
            storage.save_upload(album_id, file[0].file)
        return start_album(album_id)

    def start_album(album_id: str, credit: Credit | None = None) -> AlbumCreated:
        try:
            check_zip(storage.upload_path(album_id))
        except BadZip as problem:
            shutil.rmtree(storage.upload_path(album_id).parent)
            raise HTTPException(400, str(problem)) from problem
        database.create_album(album_id, credit)
        app.state.worker.submit(runner.run, album_id)
        return AlbumCreated(album_id=album_id)

    sample_file = data_dir / config.SAMPLE_FILE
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
        album_id = uuid.uuid4().hex[:12]
        with sample_file.open("rb") as file:
            storage.save_upload(album_id, file)
        return start_album(album_id, sample_credit)

    @app.get("/albums/{album_id}/status")
    def album_status(album_id: str) -> AlbumStatus:
        return find_album(album_id)

    @app.post("/albums/{album_id}/rerun", status_code=202)
    def rerun(album_id: str, from_step: str | None = None) -> AlbumStatus:
        """Try a failed album again, or repeat the work from one step."""
        status = find_album(album_id)
        if status.state == "running":
            raise HTTPException(409, "This album is still being processed")
        if from_step is None and status.step == BUILD:
            return build(album_id)
        step = from_step or status.step or next(reversed(runner.steps))
        if step not in runner.steps:
            raise HTTPException(422, f"Unknown step. Choose from: {', '.join(runner.steps)}")
        runner.restart_from(album_id, step)
        app.state.worker.submit(runner.run, album_id)
        return find_album(album_id)

    @app.get("/albums/{album_id}/photos")
    def list_photos(album_id: str) -> list[Photo]:
        find_album(album_id)
        return database.photos(album_id)

    @app.get("/albums/{album_id}/photos/{photo_id}/image")
    def photo_image(album_id: str, photo_id: int) -> FileResponse:
        find_album(album_id)
        path = storage.small_path(album_id, photo_id)
        if not path.exists():
            raise HTTPException(404, "Photo not found")
        return FileResponse(path, media_type="image/jpeg")

    @app.get("/albums/{album_id}/photos/{photo_id}/original")
    def original_photo(album_id: str, photo_id: int) -> FileResponse:
        """Used only for print."""
        find_album(album_id)
        try:
            return FileResponse(storage.original_path(album_id, photo_id))
        except FileNotFoundError as error:
            raise HTTPException(404, "Photo not found") from error

    @app.get("/albums/{album_id}/photos/{photo_id}/faces/{face}")
    def face_image(album_id: str, photo_id: int, face: int) -> Response:
        find_album(album_id)
        photo = next((item for item in database.photos(album_id) if item.id == photo_id), None)
        if photo is None or not 0 <= face < len(photo.faces):
            raise HTTPException(404, "Face not found")
        picture = crop_face(storage.read_small(album_id, photo_id), photo.faces[face])
        return Response(picture, media_type="image/jpeg")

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
        if status.state == "running":
            raise HTTPException(409, "This album is still being processed")
        if len(status.done_steps) < len(runner.steps):
            raise HTTPException(409, "The photos are not sorted yet")
        database.set_state(album_id, "running", step=BUILD)
        app.state.worker.submit(runner.build, album_id)
        return find_album(album_id)

    def finished_album(album_id: str) -> Album:
        """The album, if it is made and nothing is changing it right now."""
        if find_album(album_id).state == "running":
            raise HTTPException(409, "This album is still being processed")
        return latest_album(album_id)

    def start_job(album_id: str, step: str) -> AlbumStatus:
        finished_album(album_id)
        database.set_state(album_id, "running", step=step)
        worker_for(step).submit(runner.jobs[step], album_id)
        return find_album(album_id)

    @app.post("/albums/{album_id}/review", status_code=202)
    def review(album_id: str) -> AlbumStatus:
        """Let the art director improve the album."""
        return start_job(album_id, REVIEW)

    @app.post("/albums/{album_id}/print", status_code=202)
    def print_album(album_id: str) -> AlbumStatus:
        """Make the print JPGs. Pages that were printed before are not made again."""
        album = finished_album(album_id)
        if storage.print_path(album_id, album.fingerprint()).exists():
            return find_album(album_id)
        return start_job(album_id, PRINT)

    @app.get("/albums/{album_id}/print")
    def print_files(album_id: str) -> FileResponse:
        path = storage.print_path(album_id, latest_album(album_id).fingerprint())
        if not path.exists():
            raise HTTPException(404, "Make the print files first")
        return FileResponse(path, media_type="application/zip", filename="album-print.zip")

    @app.get("/albums/{album_id}/print/soft-photos")
    def soft_photos(album_id: str) -> list[SoftPhoto]:
        """Photos that may look soft in print, because they are too small for their place."""
        return find_soft_photos(latest_album(album_id), storage)

    @app.get("/albums/{album_id}/reviews")
    def list_reviews(album_id: str) -> list[Look]:
        find_album(album_id)
        return database.reviews(album_id)

    @app.get("/albums/{album_id}/reviews/{name}")
    def review_picture(album_id: str, name: str) -> FileResponse:
        find_album(album_id)
        try:
            path = storage.picture_path(album_id, name)
        except ValueError as error:
            raise HTTPException(404, "Picture not found") from error
        if not path.exists():
            raise HTTPException(404, "Picture not found")
        return FileResponse(path, media_type="image/jpeg")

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


app = create_app()
