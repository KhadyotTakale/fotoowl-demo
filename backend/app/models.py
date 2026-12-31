"""Pydantic models shared by the whole backend."""

import hashlib
from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, Field, field_validator

from app import config


class Ceremony(StrEnum):
    haldi = "haldi"
    mehndi = "mehndi"
    shaadi = "shaadi"
    reception = "reception"
    bidaai = "bidaai"
    other = "other"


CeremonySource = Literal["clip", "trained", "time", "user"]
AlbumState = Literal["running", "ready", "failed"]


class Box(BaseModel):
    """A rectangle. For photos, numbers are shares of the photo, from 0 to 1."""

    x: float
    y: float
    w: float
    h: float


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
    colour: str = "#1b1a19"  # a strong, dark colour from the photo
    repeat_group: int | None = None
    is_spare: bool = False
    faces: list[Box] = Field(default_factory=list)


class SkippedFile(BaseModel):
    file_name: str
    reason: str


class Credit(BaseModel):
    """Who took the photos. Open-licence photos must never be shown without it."""

    author: str
    author_link: str
    licence: str
    licence_link: str


class Sample(BaseModel):
    """The sample wedding that a visitor can try without own photos."""

    photos: int  # 0 if there is no sample on this computer
    credit: Credit
    album_id: str | None = None  # a finished album of the sample, if there is one


class AlbumStatus(BaseModel):
    album_id: str
    state: AlbumState
    step: str | None = None
    done_steps: list[str] = Field(default_factory=list)
    error: str | None = None
    skipped: list[SkippedFile] = Field(default_factory=list)
    has_album: bool = False
    progress: str | None = None  # such as "Page 3 of 9", during long work
    credit: Credit | None = None
    outdated: bool = False  # corrected after the album was made


class AlbumCreated(BaseModel):
    album_id: str


class CeremonyChange(BaseModel):
    ceremony: Ceremony


class PlannedPage(BaseModel):
    ceremony: Ceremony
    title: str = ""
    photos: list[int]


class StoryPlan(BaseModel):
    """What the LLM is allowed to answer."""

    pages: list[PlannedPage]


class Placement(BaseModel):
    photo_id: int
    box: Box  # on the spread, in inches
    crop: Box  # the part of the photo that is shown, as shares


class AlbumPage(BaseModel):
    page: int
    ceremony: Ceremony
    title: str
    template: str
    photos: list[int]  # the first one is the big one
    placements: list[Placement]
    text: Box  # room for the title, in inches
    colour: str  # taken from the big photo


class AlbumCard(BaseModel):
    """One of the user's albums on the first screen."""

    album_id: str
    photos: int
    pages: int
    first_page: AlbumPage | None = None  # none while the album is still being made


class Album(BaseModel):
    album_id: str
    version: int = 1
    style: Literal["editorial"] = "editorial"
    planned_by: Literal["ai", "rules"]
    pages: list[AlbumPage]

    def fingerprint(self) -> str:
        """The same pages always give the same text. Version numbers are used again after undo."""
        text = "".join(page.model_dump_json() for page in self.pages)
        return hashlib.sha256(text.encode()).hexdigest()[:16]


class AddPhotos(BaseModel):
    action: Literal["add_photos"]
    page: int
    search: str = ""
    people: list[str] = Field(default_factory=list)
    ceremony: Ceremony | None = None
    count: int = Field(default=1, ge=1, le=3)


class RemovePhoto(BaseModel):
    action: Literal["remove_photo"]
    page: int
    photo_id: int


class SwapPhoto(BaseModel):
    action: Literal["swap_photo"]
    page: int
    photo_id: int
    search: str = ""
    people: list[str] = Field(default_factory=list)
    new_photo_id: int | None = None


class SetHero(BaseModel):
    action: Literal["set_hero"]
    page: int
    photo_id: int | None = None
    search: str = ""
    people: list[str] = Field(default_factory=list)


class MakeBigger(BaseModel):
    action: Literal["make_bigger"]
    page: int
    photo_id: int


class SimplifyPage(BaseModel):
    action: Literal["simplify_page"]
    page: int


class NoAction(BaseModel):
    action: Literal["no_action"]
    reason: str


Action = Annotated[
    AddPhotos | RemovePhoto | SwapPhoto | SetHero | MakeBigger | SimplifyPage | NoAction,
    Field(discriminator="action"),
]
Points = Annotated[int, Field(ge=0, le=2)]


class Review(BaseModel):
    """What the art director is allowed to answer about one page.

    A fifth question, whether photos look alike, is answered by code.
    """

    strong_main_photo: Points
    balance_and_space: Points
    matching_light: Points
    people_visible: Points
    reason: str
    fix: Action

    @property
    def points(self) -> int:
        return (
            self.strong_main_photo
            + self.balance_and_space
            + self.matching_light
            + self.people_visible
        )


class Look(BaseModel):
    """One look of the art director at one page."""

    page: int
    look: int
    score: int
    reason: str
    fix: str  # what was tried after this look, in words
    kept: bool = False  # true for the version that stayed
    picture: str = ""  # file name


class ChatMessage(BaseModel):
    request_id: str = Field(min_length=8, max_length=64)
    message: str = Field(min_length=1, max_length=500)
    page: int = 1


class ActionRequest(BaseModel):
    """A change made by clicking. It is the same kind of action the LLM may pick."""

    request_id: str = Field(min_length=8, max_length=64)
    action: Action


class ChatAnswer(BaseModel):
    changed: bool
    reply: str
    page: int | None = None


class SoftPhoto(BaseModel):
    """A photo that is too small for its place in print."""

    page: int
    photo_id: int
    dots_per_inch: int


class FaceRef(BaseModel):
    """One face: which photo, and its place in that photo's list of faces."""

    photo_id: int
    face: int


class Person(BaseModel):
    id: int
    name: str = ""  # empty until the user names the group
    faces: list[FaceRef]


class NewName(BaseModel):
    name: Annotated[str, Field(max_length=config.MAX_NAME_LENGTH)]

    @field_validator("name")
    @classmethod
    def one_line(cls, name: str) -> str:
        """Names go into the text for the LLM, so they must stay on one line."""
        return " ".join(name.split())
