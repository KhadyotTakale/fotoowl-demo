"""SQLite: album progress and photo details. Photos themselves are files."""

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from app.models import Album, AlbumStatus, Photo, SkippedFile

SCHEMA = """
CREATE TABLE IF NOT EXISTS albums (
    id TEXT PRIMARY KEY,
    state TEXT NOT NULL,
    step TEXT,
    error TEXT,
    skipped TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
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
CREATE TABLE IF NOT EXISTS album_versions (
    album_id TEXT NOT NULL REFERENCES albums(id),
    version INTEGER NOT NULL,
    album TEXT NOT NULL,
    PRIMARY KEY (album_id, version)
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

    def create_album(self, album_id: str) -> None:
        with self._open() as db:
            db.execute("INSERT INTO albums (id, state) VALUES (?, 'running')", (album_id,))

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
            row = db.execute("SELECT * FROM albums WHERE id = ?", (album_id,)).fetchone()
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

    def add_version(self, album: Album) -> Album:
        """Save the album as its next version."""
        with self._open() as db:
            db.execute("BEGIN IMMEDIATE")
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
