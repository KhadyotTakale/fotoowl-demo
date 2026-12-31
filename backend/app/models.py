"""Pydantic models shared by the whole backend."""

from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field


class Ceremony(StrEnum):
    haldi = "haldi"
    mehndi = "mehndi"
    shaadi = "shaadi"
    reception = "reception"
    bidaai = "bidaai"
    other = "other"


CeremonySource = Literal["clip", "trained", "time", "user"]
AlbumState = Literal["running", "ready", "failed"]


class Photo(BaseModel):
    id: int
    file_name: str
    taken_at: datetime | None = None
    width: int = 0  # of the small upright copy
    height: int = 0
    ceremony: Ceremony | None = None
    ceremony_score: float | None = None
    ceremony_source: CeremonySource | None = None
    ceremony_scores: dict[Ceremony, float] = Field(default_factory=dict)
    needs_review: bool = False
    sharpness: float | None = None
    repeat_group: int | None = None
    is_spare: bool = False


class SkippedFile(BaseModel):
    file_name: str
    reason: str


class AlbumStatus(BaseModel):
    album_id: str
    state: AlbumState
    step: str | None = None
    done_steps: list[str] = Field(default_factory=list)
    error: str | None = None
    skipped: list[SkippedFile] = Field(default_factory=list)


class AlbumCreated(BaseModel):
    album_id: str


class CeremonyChange(BaseModel):
    ceremony: Ceremony
