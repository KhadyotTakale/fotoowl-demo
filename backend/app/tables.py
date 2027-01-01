"""The PostgreSQL tables. After a change here, add a migration: see the README."""

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    ARRAY,
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Identity,
    Integer,
    MetaData,
    Table,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB

PHOTO_NUMBERS = 512  # OpenCLIP ViT-B-32
FACE_NUMBERS = 128  # SFace

metadata = MetaData()


def album_id() -> Column:
    """Everything that belongs to an album goes away with it."""
    return Column("album_id", Text, ForeignKey("albums.id", ondelete="CASCADE"), primary_key=True)


albums = Table(
    "albums",
    metadata,
    Column("id", Text, primary_key=True),
    Column("number", BigInteger, Identity(always=True), unique=True, nullable=False),
    Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
    Column("state", Text, nullable=False),
    Column("step", Text),
    Column("done_steps", ARRAY(Text), server_default=text("'{}'"), nullable=False),
    Column("progress", Text),
    Column("error", Text),
    Column("skipped", JSONB, server_default=text("'[]'"), nullable=False),
    Column("credit", JSONB(none_as_null=True)),
    Column("outdated", Boolean, server_default=text("false"), nullable=False),
    Column("reviewed_version", Integer),
    CheckConstraint("state IN ('running', 'ready', 'failed')", name="albums_state"),
)

photos = Table(
    "photos",
    metadata,
    album_id(),
    Column("id", Integer, primary_key=True),
    Column("details", JSONB, nullable=False),
)

people = Table(
    "people",
    metadata,
    album_id(),
    Column("id", Integer, primary_key=True),
    Column("details", JSONB, nullable=False),
)

album_versions = Table(
    "album_versions",
    metadata,
    album_id(),
    Column("version", Integer, primary_key=True),
    Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
    Column("album", JSONB, nullable=False),
)

page_reviews = Table(
    "page_reviews",
    metadata,
    album_id(),
    Column("page", Integer, primary_key=True),
    Column("look", Integer, primary_key=True),
    Column("details", JSONB, nullable=False),
)

chat_requests = Table(
    "chat_requests",
    metadata,
    album_id(),
    Column("request_id", Text, primary_key=True),
    Column("answer", JSONB, nullable=False),
)

ai_cache = Table(
    "ai_cache",
    metadata,
    Column("key", Text, primary_key=True),
    Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
    Column("answer", Text, nullable=False),
)

# Two tables, because the two kinds of numbers must never be compared with each other.
photo_embeddings = Table(
    "photo_embeddings",
    metadata,
    album_id(),
    Column("photo_id", Integer, primary_key=True),
    Column("numbers", Vector(PHOTO_NUMBERS), nullable=False),
)

face_embeddings = Table(
    "face_embeddings",
    metadata,
    album_id(),
    Column("photo_id", Integer, primary_key=True),
    Column("face", Integer, primary_key=True),
    Column("numbers", Vector(FACE_NUMBERS), nullable=False),
)
