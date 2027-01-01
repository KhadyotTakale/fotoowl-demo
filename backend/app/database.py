"""The only code that talks to PostgreSQL."""

from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager

import numpy as np
from sqlalchemy import (
    Connection,
    all_,
    create_engine,
    delete,
    exists,
    func,
    insert,
    literal,
    select,
    update,
)
from sqlalchemy.dialects.postgresql import insert as upsert

from app import config
from app.models import (
    Album,
    AlbumCard,
    AlbumStatus,
    ChatAnswer,
    Credit,
    FaceRef,
    Look,
    Person,
    Photo,
    SkippedFile,
)
from app.tables import (
    FACE_NUMBERS,
    ai_cache,
    album_versions,
    albums,
    chat_requests,
    face_embeddings,
    page_reviews,
    people,
    photo_embeddings,
    photos,
)


class Database:
    """Safe to use from many threads, and from the API and the workers at the same time."""

    def __init__(self, url: str | None = None) -> None:
        self.engine = create_engine(
            url or config.settings.database_url.get_secret_value(),
            pool_size=config.DATABASE_CONNECTIONS,
            max_overflow=config.DATABASE_CONNECTIONS,
            hide_parameters=True,  # errors must not show names or messages
            pool_pre_ping=True,  # a restart of the database does not break the next request
            connect_args={"connect_timeout": config.CONNECT_SECONDS},
        )

    def check(self) -> None:
        """Raises an error if the database cannot be used."""
        with self.engine.connect() as db:
            db.execute(select(1))

    @contextmanager
    def one_at_a_time(self, kind: str, album_id: str) -> Iterator[None]:
        """Wait until nobody else does this kind of work on this album.

        PostgreSQL holds the lock, so it also works between programs, and it is released by
        itself if the program stops.
        """
        key = func.hashtext(f"{kind}:{album_id}")
        with self.engine.connect().execution_options(isolation_level="AUTOCOMMIT") as db:
            db.execute(select(func.pg_advisory_lock(key)))
            try:
                yield
            finally:
                db.execute(select(func.pg_advisory_unlock(key)))

    def create_album(self, album_id: str, credit: Credit | None = None) -> None:
        saved = credit.model_dump(mode="json") if credit else None
        with self.engine.begin() as db:
            db.execute(insert(albums).values(id=album_id, state="running", credit=saved))

    def set_progress(self, album_id: str, progress: str | None) -> None:
        self._change_album(album_id, progress=progress)

    def set_outdated(self, album_id: str, outdated: bool) -> None:
        """Remember that a ceremony or a name was corrected after the album was made."""
        self._change_album(album_id, outdated=outdated)

    def _change_album(self, album_id: str, **values: object) -> None:
        with self.engine.begin() as db:
            db.execute(update(albums).where(albums.c.id == album_id).values(**values))

    def recent_albums(self, limit: int) -> list[AlbumCard]:
        """The user's own albums, newest first. The sample is shown in its own place."""
        count = select(func.count()).where(photos.c.album_id == albums.c.id).scalar_subquery()
        query = (
            select(albums.c.id, count.label("photos"), self._latest().label("album"))
            .where(albums.c.credit.is_(None), albums.c.state != "failed")
            .order_by(albums.c.number.desc())
            .limit(limit)
        )
        with self.engine.connect() as db:
            rows = db.execute(query).all()
        cards = []
        for row in rows:
            album = Album.model_validate(row.album) if row.album else None
            cards.append(
                AlbumCard(
                    album_id=row.id,
                    photos=row.photos,
                    pages=len(album.pages) if album else 0,
                    first_page=album.pages[0] if album else None,
                )
            )
        return cards

    @staticmethod
    def _latest():  # noqa: ANN205
        """The newest version of the album in the outer query."""
        return (
            select(album_versions.c.album)
            .where(album_versions.c.album_id == albums.c.id)
            .order_by(album_versions.c.version.desc())
            .limit(1)
            .scalar_subquery()
        )

    def finished_sample(self) -> str | None:
        """The newest finished album that was made from the sample photos."""
        query = (
            select(albums.c.id)
            .where(albums.c.credit.is_not(None), albums.c.state == "ready")
            .where(exists().where(album_versions.c.album_id == albums.c.id))
            .order_by(albums.c.number.desc())
            .limit(1)
        )
        with self.engine.connect() as db:
            return db.scalar(query)

    def set_state(
        self, album_id: str, state: str, step: str | None = None, error: str | None = None
    ) -> None:
        self._change_album(album_id, state=state, step=step, error=error)

    def start(self, album_id: str, step: str | None, forget: Iterable[str] = ()) -> bool:
        """Mark the album as running, unless it already is. True for only one of many callers.

        Checking and changing are one statement, so two requests can never both start a job.
        """
        left = albums.c.done_steps
        for name in forget:
            left = func.array_remove(left, name)
        query = (
            update(albums)
            .where(albums.c.id == album_id, albums.c.state != "running")
            .values(state="running", step=step, error=None, done_steps=left)
            .returning(albums.c.id)
        )
        with self.engine.begin() as db:
            return db.scalar(query) is not None

    def status(self, album_id: str) -> AlbumStatus | None:
        has_album = exists().where(album_versions.c.album_id == albums.c.id).label("has_album")
        with self.engine.connect() as db:
            row = db.execute(select(albums, has_album).where(albums.c.id == album_id)).first()
        if row is None:
            return None
        return AlbumStatus(
            album_id=album_id,
            state=row.state,
            step=row.step,
            done_steps=row.done_steps,
            error=row.error,
            skipped=row.skipped,
            has_album=row.has_album,
            progress=row.progress,
            outdated=row.outdated and row.has_album,
            credit=row.credit,
        )

    def unfinished_albums(self) -> list[str]:
        query = select(albums.c.id).where(albums.c.state == "running").order_by(albums.c.number)
        with self.engine.connect() as db:
            return list(db.scalars(query))

    def mark_done(self, album_id: str, step: str) -> None:
        with self.engine.begin() as db:
            db.execute(
                update(albums)
                .where(albums.c.id == album_id, literal(step) != all_(albums.c.done_steps))
                .values(done_steps=func.array_append(albums.c.done_steps, step))
            )

    def set_skipped(self, album_id: str, skipped: list[SkippedFile]) -> None:
        self._change_album(album_id, skipped=[item.model_dump() for item in skipped])

    def photos(self, album_id: str) -> list[Photo]:
        query = select(photos.c.details).where(photos.c.album_id == album_id).order_by(photos.c.id)
        with self.engine.connect() as db:
            return [Photo.model_validate(details) for details in db.scalars(query)]

    def replace_photos(self, album_id: str, new: list[Photo]) -> None:
        rows = [
            {"album_id": album_id, "id": photo.id, "details": photo.model_dump(mode="json")}
            for photo in new
        ]
        with self.engine.begin() as db:
            db.execute(delete(photos).where(photos.c.album_id == album_id))
            if rows:
                db.execute(insert(photos), rows)

    def update_photo(self, album_id: str, photo_id: int, changes: dict[str, object]) -> Photo:
        """Change only the given fields, so a step never undoes what a user just changed."""
        this = (photos.c.album_id == album_id) & (photos.c.id == photo_id)
        with self.engine.begin() as db:
            details = db.scalar(select(photos.c.details).where(this).with_for_update())
            if details is None:
                raise KeyError(photo_id)
            photo = Photo.model_validate(details)
            if "ceremony" in changes and photo.ceremony_source == "user":
                if changes.get("ceremony_source") != "user":
                    return photo
            photo = Photo.model_validate({**photo.model_dump(), **changes})
            db.execute(update(photos).where(this).values(details=photo.model_dump(mode="json")))
            return photo

    def save_embeddings(self, album_id: str, ids: list[int], vectors: np.ndarray) -> None:
        rows = [
            {"album_id": album_id, "photo_id": photo_id, "numbers": numbers}
            for photo_id, numbers in zip(ids, vectors, strict=True)
        ]
        with self.engine.begin() as db:
            db.execute(delete(photo_embeddings).where(photo_embeddings.c.album_id == album_id))
            if rows:
                db.execute(insert(photo_embeddings), rows)

    def embeddings(self, album_id: str) -> tuple[list[int], np.ndarray] | None:
        query = (
            select(photo_embeddings.c.photo_id, photo_embeddings.c.numbers)
            .where(photo_embeddings.c.album_id == album_id)
            .order_by(photo_embeddings.c.photo_id)
        )
        with self.engine.connect() as db:
            rows = db.execute(query).all()
        return ([row.photo_id for row in rows], as_array(rows)) if rows else None

    def search_photos(
        self, album_id: str, wanted: np.ndarray, at_least: float
    ) -> list[tuple[int, float]]:
        """Photos that are most like the wanted numbers, best first, with how alike they are.

        pgvector compares with every photo of the album. That is exact, and fast enough for a few
        hundred photos.
        """
        distance = photo_embeddings.c.numbers.cosine_distance(wanted)
        query = (
            select(photo_embeddings.c.photo_id, (1 - distance).label("likeness"))
            .where(photo_embeddings.c.album_id == album_id, 1 - distance >= at_least)
            .order_by(distance, photo_embeddings.c.photo_id)
        )
        with self.engine.connect() as db:
            return [(row.photo_id, row.likeness) for row in db.execute(query)]

    def save_face_numbers(self, album_id: str, refs: list[FaceRef], numbers: np.ndarray) -> None:
        rows = [
            {"album_id": album_id, "photo_id": ref.photo_id, "face": ref.face, "numbers": found}
            for ref, found in zip(refs, numbers, strict=True)
        ]
        with self.engine.begin() as db:
            db.execute(delete(face_embeddings).where(face_embeddings.c.album_id == album_id))
            if rows:
                db.execute(insert(face_embeddings), rows)

    def face_numbers(self, album_id: str) -> tuple[list[FaceRef], np.ndarray]:
        table = face_embeddings.c
        query = (
            select(table.photo_id, table.face, table.numbers)
            .where(table.album_id == album_id)
            .order_by(table.photo_id, table.face)
        )
        with self.engine.connect() as db:
            rows = db.execute(query).all()
        refs = [FaceRef(photo_id=row.photo_id, face=row.face) for row in rows]
        return refs, as_array(rows) if rows else np.empty((0, FACE_NUMBERS), np.float32)

    def people(self, album_id: str) -> list[Person]:
        with self.engine.connect() as db:
            return self._read_people(db, album_id)

    def change_people(
        self, album_id: str, change: Callable[[list[Person]], list[Person]]
    ) -> list[Person]:
        """Read, change and save in one go, so two quick edits never undo each other."""
        with self._locked(album_id) as db:
            new = change(self._read_people(db, album_id))
            db.execute(delete(people).where(people.c.album_id == album_id))
            rows = [
                {"album_id": album_id, "id": person.id, "details": person.model_dump(mode="json")}
                for person in new
            ]
            if rows:
                db.execute(insert(people), rows)
            return new

    @contextmanager
    def _locked(self, album_id: str) -> Iterator[Connection]:
        """One transaction that makes other changes to the same album wait."""
        with self.engine.begin() as db:
            db.execute(select(albums.c.id).where(albums.c.id == album_id).with_for_update())
            yield db

    @staticmethod
    def _read_people(db: Connection, album_id: str) -> list[Person]:
        query = select(people.c.details).where(people.c.album_id == album_id).order_by(people.c.id)
        return [Person.model_validate(details) for details in db.scalars(query)]

    def add_version(self, album: Album) -> Album:
        """Save the album as its next version."""
        with self._locked(album.album_id) as db:
            return self._insert_version(db, album)

    @staticmethod
    def _last_version(db: Connection, album_id: str) -> int:
        query = select(func.max(album_versions.c.version))
        return db.scalar(query.where(album_versions.c.album_id == album_id)) or 0

    def _insert_version(self, db: Connection, album: Album) -> Album:
        version = self._last_version(db, album.album_id) + 1
        album = album.model_copy(update={"version": version})
        db.execute(
            insert(album_versions).values(
                album_id=album.album_id, version=version, album=album.model_dump(mode="json")
            )
        )
        return album

    def undo(self, album_id: str) -> bool:
        """Go back one version. The first version always stays."""
        with self._locked(album_id) as db:
            last = self._last_version(db, album_id)
            if last < 2:
                return False
            this = (album_versions.c.album_id == album_id) & (album_versions.c.version == last)
            db.execute(delete(album_versions).where(this))
            # The art director's notes belong to the version it made, so they go too.
            reviewed = select(albums.c.reviewed_version).where(albums.c.id == album_id)
            if db.scalar(reviewed) == last:
                db.execute(delete(page_reviews).where(page_reviews.c.album_id == album_id))
            return True

    def chat_answer(self, album_id: str, request_id: str) -> ChatAnswer | None:
        query = select(chat_requests.c.answer).where(
            chat_requests.c.album_id == album_id, chat_requests.c.request_id == request_id
        )
        with self.engine.connect() as db:
            answer = db.scalar(query)
        return ChatAnswer.model_validate(answer) if answer else None

    def save_chat(
        self, album_id: str, request_id: str, answer: ChatAnswer, album: Album | None
    ) -> ChatAnswer:
        """Save the answer and the new version together, so one never exists without the other."""
        with self._locked(album_id) as db:
            if album:
                state = db.scalar(select(albums.c.state).where(albums.c.id == album_id))
                if state == "running" or self._last_version(db, album_id) != album.version:
                    reply = "The album was changed in another place just now. Please try again."
                    answer = ChatAnswer(changed=False, reply=reply)
                else:
                    self._insert_version(db, album)
            db.execute(
                insert(chat_requests).values(
                    album_id=album_id, request_id=request_id, answer=answer.model_dump(mode="json")
                )
            )
        return answer

    def replace_reviews(self, album_id: str, looks: list[Look], version: int | None) -> None:
        """Save the art director's notes, and which album version they belong to."""
        rows = [
            {
                "album_id": album_id,
                "page": look.page,
                "look": look.look,
                "details": look.model_dump(mode="json"),
            }
            for look in looks
        ]
        with self._locked(album_id) as db:
            change = update(albums).where(albums.c.id == album_id)
            db.execute(change.values(reviewed_version=version))
            db.execute(delete(page_reviews).where(page_reviews.c.album_id == album_id))
            if rows:
                db.execute(insert(page_reviews), rows)

    def reviews(self, album_id: str) -> list[Look]:
        query = (
            select(page_reviews.c.details)
            .where(page_reviews.c.album_id == album_id)
            .order_by(page_reviews.c.page, page_reviews.c.look)
        )
        with self.engine.connect() as db:
            return [Look.model_validate(details) for details in db.scalars(query)]

    def latest_album(self, album_id: str) -> Album | None:
        query = (
            select(album_versions.c.album)
            .where(album_versions.c.album_id == album_id)
            .order_by(album_versions.c.version.desc())
            .limit(1)
        )
        with self.engine.connect() as db:
            album = db.scalar(query)
        return Album.model_validate(album) if album else None

    def cached_answer(self, key: str) -> str | None:
        with self.engine.connect() as db:
            return db.scalar(select(ai_cache.c.answer).where(ai_cache.c.key == key))

    def cache_answer(self, key: str, answer: str) -> None:
        new = upsert(ai_cache).values(key=key, answer=answer)
        with self.engine.begin() as db:
            db.execute(new.on_conflict_do_update(index_elements=["key"], set_={"answer": answer}))


def as_array(rows: list) -> np.ndarray:
    return np.array([row.numbers for row in rows], dtype=np.float32)
