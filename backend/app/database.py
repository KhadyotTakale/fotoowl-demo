"""SQLite: album progress and photo details. Photos themselves are files."""

import json
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

from app.models import (
    Album,
    AlbumCard,
    AlbumStatus,
    ChatAnswer,
    Credit,
    Look,
    Person,
    Photo,
    SkippedFile,
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS albums (
    id TEXT PRIMARY KEY,
    state TEXT NOT NULL,
    step TEXT,
    error TEXT,
    skipped TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS album_extras (
    album_id TEXT PRIMARY KEY REFERENCES albums(id),
    credit TEXT,
    progress TEXT
);
CREATE TABLE IF NOT EXISTS album_flags (
    album_id TEXT PRIMARY KEY REFERENCES albums(id),
    outdated INTEGER NOT NULL DEFAULT 0,
    reviewed_version INTEGER
);
CREATE TABLE IF NOT EXISTS done_steps (
    album_id TEXT NOT NULL REFERENCES albums(id),
    step TEXT NOT NULL,
    PRIMARY KEY (album_id, step)
);
CREATE TABLE IF NOT EXISTS photos (
    album_id TEXT NOT NULL REFERENCES albums(id),
    id INTEGER NOT NULL,
    details TEXT NOT NULL,
    PRIMARY KEY (album_id, id)
);
CREATE TABLE IF NOT EXISTS people (
    album_id TEXT NOT NULL REFERENCES albums(id),
    id INTEGER NOT NULL,
    details TEXT NOT NULL,
    PRIMARY KEY (album_id, id)
);
CREATE TABLE IF NOT EXISTS album_versions (
    album_id TEXT NOT NULL REFERENCES albums(id),
    version INTEGER NOT NULL,
    album TEXT NOT NULL,
    PRIMARY KEY (album_id, version)
);
CREATE TABLE IF NOT EXISTS page_reviews (
    album_id TEXT NOT NULL REFERENCES albums(id),
    page INTEGER NOT NULL,
    look INTEGER NOT NULL,
    details TEXT NOT NULL,
    PRIMARY KEY (album_id, page, look)
);
CREATE TABLE IF NOT EXISTS chat_requests (
    album_id TEXT NOT NULL REFERENCES albums(id),
    request_id TEXT NOT NULL,
    answer TEXT NOT NULL,
    PRIMARY KEY (album_id, request_id)
);
CREATE TABLE IF NOT EXISTS ai_cache (
    key TEXT PRIMARY KEY,
    answer TEXT NOT NULL
);
"""


class Database:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with self._open() as db:
            db.execute("PRAGMA journal_mode = WAL")
            db.executescript(SCHEMA)

    @contextmanager
    def _open(self) -> Iterator[sqlite3.Connection]:
        """One connection per use, so background work and requests never share one."""
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def create_album(self, album_id: str, credit: Credit | None = None) -> None:
        with self._open() as db:
            db.execute("INSERT INTO albums (id, state) VALUES (?, 'running')", (album_id,))
            db.execute(
                "INSERT INTO album_extras VALUES (?, ?, NULL)",
                (album_id, credit.model_dump_json() if credit else None),
            )

    def set_progress(self, album_id: str, progress: str | None) -> None:
        with self._open() as db:
            db.execute(
                "UPDATE album_extras SET progress = ? WHERE album_id = ?", (progress, album_id)
            )

    def set_outdated(self, album_id: str, outdated: bool) -> None:
        """Remember that a ceremony or a name was corrected after the album was made."""
        with self._open() as db:
            db.execute(
                """INSERT INTO album_flags (album_id, outdated) VALUES (?, ?)
                ON CONFLICT (album_id) DO UPDATE SET outdated = excluded.outdated""",
                (album_id, int(outdated)),
            )

    def recent_albums(self, limit: int) -> list[AlbumCard]:
        """The user's own albums, newest first. The sample is shown in its own place."""
        with self._open() as db:
            rows = db.execute(
                """SELECT albums.id,
                (SELECT COUNT(*) FROM photos WHERE album_id = albums.id) AS photos,
                (SELECT album FROM album_versions WHERE album_id = albums.id
                 ORDER BY version DESC LIMIT 1) AS album
                FROM albums LEFT JOIN album_extras ON album_id = albums.id
                WHERE credit IS NULL AND state != 'failed'
                ORDER BY albums.rowid DESC LIMIT ?""",
                (limit,),
            ).fetchall()
        cards = []
        for row in rows:
            album = Album.model_validate_json(row["album"]) if row["album"] else None
            cards.append(
                AlbumCard(
                    album_id=row["id"],
                    photos=row["photos"],
                    pages=len(album.pages) if album else 0,
                    first_page=album.pages[0] if album else None,
                )
            )
        return cards

    def finished_sample(self) -> str | None:
        """The newest finished album that was made from the sample photos."""
        with self._open() as db:
            row = db.execute(
                """SELECT albums.id FROM albums JOIN album_extras ON album_id = albums.id
                WHERE credit IS NOT NULL AND state = 'ready'
                AND EXISTS (SELECT 1 FROM album_versions WHERE album_id = albums.id)
                ORDER BY albums.rowid DESC LIMIT 1"""
            ).fetchone()
        return row["id"] if row else None

    def set_state(
        self, album_id: str, state: str, step: str | None = None, error: str | None = None
    ) -> None:
        with self._open() as db:
            db.execute(
                "UPDATE albums SET state = ?, step = ?, error = ? WHERE id = ?",
                (state, step, error, album_id),
            )

    def status(self, album_id: str) -> AlbumStatus | None:
        with self._open() as db:
            row = db.execute(
                """SELECT albums.*, credit, progress, outdated,
                EXISTS (SELECT 1 FROM album_versions WHERE album_id = albums.id) AS has_album
                FROM albums LEFT JOIN album_extras ON album_extras.album_id = albums.id
                LEFT JOIN album_flags ON album_flags.album_id = albums.id WHERE albums.id = ?""",
                (album_id,),
            ).fetchone()
            if row is None:
                return None
            done = db.execute(
                "SELECT step FROM done_steps WHERE album_id = ? ORDER BY rowid", (album_id,)
            ).fetchall()
        return AlbumStatus(
            album_id=album_id,
            state=row["state"],
            step=row["step"],
            done_steps=[item["step"] for item in done],
            error=row["error"],
            skipped=json.loads(row["skipped"]),
            has_album=bool(row["has_album"]),
            progress=row["progress"],
            outdated=bool(row["outdated"] and row["has_album"]),
            credit=Credit.model_validate_json(row["credit"]) if row["credit"] else None,
        )

    def unfinished_albums(self) -> list[str]:
        with self._open() as db:
            rows = db.execute("SELECT id FROM albums WHERE state = 'running' ORDER BY rowid")
            return [row["id"] for row in rows]

    def mark_done(self, album_id: str, step: str) -> None:
        with self._open() as db:
            db.execute("INSERT OR IGNORE INTO done_steps VALUES (?, ?)", (album_id, step))

    def forget_steps(self, album_id: str, steps: list[str]) -> None:
        with self._open() as db:
            db.executemany(
                "DELETE FROM done_steps WHERE album_id = ? AND step = ?",
                [(album_id, step) for step in steps],
            )

    def set_skipped(self, album_id: str, skipped: list[SkippedFile]) -> None:
        with self._open() as db:
            db.execute(
                "UPDATE albums SET skipped = ? WHERE id = ?",
                (json.dumps([item.model_dump() for item in skipped]), album_id),
            )

    def photos(self, album_id: str) -> list[Photo]:
        with self._open() as db:
            rows = db.execute(
                "SELECT details FROM photos WHERE album_id = ? ORDER BY id", (album_id,)
            )
            return [Photo.model_validate_json(row["details"]) for row in rows]

    def replace_photos(self, album_id: str, photos: list[Photo]) -> None:
        with self._open() as db:
            db.execute("DELETE FROM photos WHERE album_id = ?", (album_id,))
            db.executemany(
                "INSERT INTO photos VALUES (?, ?, ?)",
                [(album_id, photo.id, photo.model_dump_json()) for photo in photos],
            )

    def update_photo(self, album_id: str, photo_id: int, changes: dict[str, object]) -> Photo:
        """Change only the given fields, so a step never undoes what a user just changed."""
        with self._open() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT details FROM photos WHERE album_id = ? AND id = ?", (album_id, photo_id)
            ).fetchone()
            if row is None:
                raise KeyError(photo_id)
            photo = Photo.model_validate_json(row["details"])
            if "ceremony" in changes and photo.ceremony_source == "user":
                if changes.get("ceremony_source") != "user":
                    return photo
            photo = Photo.model_validate({**photo.model_dump(), **changes})
            db.execute(
                "UPDATE photos SET details = ? WHERE album_id = ? AND id = ?",
                (photo.model_dump_json(), album_id, photo_id),
            )
            return photo

    def people(self, album_id: str) -> list[Person]:
        with self._open() as db:
            return self._read_people(db, album_id)

    def change_people(
        self, album_id: str, change: Callable[[list[Person]], list[Person]]
    ) -> list[Person]:
        """Read, change and save in one go, so two quick edits never undo each other."""
        with self._open() as db:
            db.execute("BEGIN IMMEDIATE")
            people = change(self._read_people(db, album_id))
            db.execute("DELETE FROM people WHERE album_id = ?", (album_id,))
            db.executemany(
                "INSERT INTO people VALUES (?, ?, ?)",
                [(album_id, person.id, person.model_dump_json()) for person in people],
            )
            return people

    @staticmethod
    def _read_people(db: sqlite3.Connection, album_id: str) -> list[Person]:
        rows = db.execute("SELECT details FROM people WHERE album_id = ? ORDER BY id", (album_id,))
        return [Person.model_validate_json(row["details"]) for row in rows]

    def add_version(self, album: Album) -> Album:
        """Save the album as its next version."""
        with self._open() as db:
            db.execute("BEGIN IMMEDIATE")
            return self._insert_version(db, album)

    @staticmethod
    def _insert_version(db: sqlite3.Connection, album: Album) -> Album:
        last = db.execute(
            "SELECT MAX(version) AS version FROM album_versions WHERE album_id = ?",
            (album.album_id,),
        ).fetchone()["version"]
        album = album.model_copy(update={"version": (last or 0) + 1})
        db.execute(
            "INSERT INTO album_versions VALUES (?, ?, ?)",
            (album.album_id, album.version, album.model_dump_json()),
        )
        return album

    def undo(self, album_id: str) -> bool:
        """Go back one version. The first version always stays."""
        with self._open() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT MAX(version) AS version FROM album_versions WHERE album_id = ?", (album_id,)
            ).fetchone()
            if (row["version"] or 0) < 2:
                return False
            key = (album_id, row["version"])
            db.execute("DELETE FROM album_versions WHERE album_id = ? AND version = ?", key)
            # The art director's notes belong to the version it made, so they go too.
            db.execute(
                """DELETE FROM page_reviews WHERE album_id = ? AND EXISTS (SELECT 1 FROM album_flags
                WHERE album_id = page_reviews.album_id AND reviewed_version = ?)""",
                key,
            )
            return True

    def chat_answer(self, album_id: str, request_id: str) -> ChatAnswer | None:
        with self._open() as db:
            row = db.execute(
                "SELECT answer FROM chat_requests WHERE album_id = ? AND request_id = ?",
                (album_id, request_id),
            ).fetchone()
        return ChatAnswer.model_validate_json(row["answer"]) if row else None

    def save_chat(
        self, album_id: str, request_id: str, answer: ChatAnswer, album: Album | None
    ) -> ChatAnswer:
        """Save the answer and the new version together, so one never exists without the other."""
        with self._open() as db:
            db.execute("BEGIN IMMEDIATE")
            if album:
                now = db.execute(
                    """SELECT state, (SELECT MAX(version) FROM album_versions
                    WHERE album_id = albums.id) AS version FROM albums WHERE id = ?""",
                    (album_id,),
                ).fetchone()
                if now["state"] == "running" or now["version"] != album.version:
                    reply = "The album was changed in another place just now. Please try again."
                    answer = ChatAnswer(changed=False, reply=reply)
                else:
                    self._insert_version(db, album)
            db.execute(
                "INSERT INTO chat_requests VALUES (?, ?, ?)",
                (album_id, request_id, answer.model_dump_json()),
            )
        return answer

    def replace_reviews(self, album_id: str, looks: list[Look], version: int | None) -> None:
        """Save the art director's notes, and which album version they belong to."""
        with self._open() as db:
            db.execute(
                """INSERT INTO album_flags (album_id, reviewed_version) VALUES (?, ?)
                ON CONFLICT (album_id)
                DO UPDATE SET reviewed_version = excluded.reviewed_version""",
                (album_id, version),
            )
            db.execute("DELETE FROM page_reviews WHERE album_id = ?", (album_id,))
            db.executemany(
                "INSERT INTO page_reviews VALUES (?, ?, ?, ?)",
                [(album_id, look.page, look.look, look.model_dump_json()) for look in looks],
            )

    def reviews(self, album_id: str) -> list[Look]:
        with self._open() as db:
            rows = db.execute(
                "SELECT details FROM page_reviews WHERE album_id = ? ORDER BY page, look",
                (album_id,),
            )
            return [Look.model_validate_json(row["details"]) for row in rows]

    def latest_album(self, album_id: str) -> Album | None:
        with self._open() as db:
            row = db.execute(
                "SELECT album FROM album_versions WHERE album_id = ? ORDER BY version DESC LIMIT 1",
                (album_id,),
            ).fetchone()
        return Album.model_validate_json(row["album"]) if row else None

    def cached_answer(self, key: str) -> str | None:
        with self._open() as db:
            row = db.execute("SELECT answer FROM ai_cache WHERE key = ?", (key,)).fetchone()
        return row["answer"] if row else None

    def cache_answer(self, key: str, answer: str) -> None:
        with self._open() as db:
            db.execute("INSERT OR REPLACE INTO ai_cache VALUES (?, ?)", (key, answer))
