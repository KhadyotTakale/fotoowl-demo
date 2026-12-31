"""Change by typing: the LLM picks one action, code finds the photos and applies it."""

import logging
from collections.abc import Callable
from threading import Lock

import numpy as np
from pydantic import RootModel

from app import config
from app.actions import CannotApply, apply_action, find_page
from app.ai_client import AiClient, AiUnavailable, BadAnswer
from app.database import Database
from app.models import (
    Action,
    AddPhotos,
    Album,
    AlbumPage,
    ChatAnswer,
    ChatMessage,
    Photo,
    SetHero,
    SwapPhoto,
)
from app.steps.embed import Embedder
from app.storage import Storage

log = logging.getLogger(__name__)


class ChosenAction(RootModel[Action]):
    """The one action the LLM may answer with."""


def describe_album(album: Album, photos: list[Photo], current_page: int) -> str:
    by_id = {photo.id: photo for photo in photos}
    lines = [f"The user is looking at page {current_page}.", "The album:"]
    for page in album.pages:
        shown = [f"{i} ({len(by_id[i].faces)} faces)" for i in page.photos]
        lines.append(
            f"page {page.page}, {page.ceremony}, title {page.title!r}: "
            f"big photo {shown[0]}, small photos {', '.join(shown[1:]) or 'none'}"
        )
    return "\n".join(lines)


def rank_photos(
    words: str, ids: list[int], vectors: np.ndarray, embedder: Embedder
) -> list[tuple[int, float]]:
    """Photos that match the words, best first, with how well they match."""
    likeness = vectors @ embedder.texts([config.SEARCH_WORDING.format(words)])[0]
    ranked = [(ids[i], float(likeness[i])) for i in np.argsort(-likeness)]
    return [
        (photo_id, score) for photo_id, score in ranked if score >= config.MIN_SEARCH_SIMILARITY
    ]


def explain_no_photo(best: list[Photo], album: Album, page: AlbumPage) -> str:
    """Why the photos that fit the words best cannot go on this page."""
    if not best:
        return "I found no photo that fits those words."
    if all(photo.ceremony != page.ceremony for photo in best):
        return f"That fits {best[0].ceremony}, but page {page.page} is a {page.ceremony} page."
    ids = {photo.id for photo in best}
    pages = [str(other.page) for other in album.pages if ids & set(other.photos)]
    if pages:
        return f"The photos that fit best are already on page {' and '.join(pages)}."
    return "The photos that fit best are repeats of one on this page."


def find_photos(
    action: Action,
    album: Album,
    photos: list[Photo],
    ids: list[int],
    vectors: np.ndarray,
    load_embedder: Callable[[], Embedder],
) -> list[int]:
    """Filter by ceremony first, then rank by meaning. Spares come after the other photos."""
    if not isinstance(action, AddPhotos | SwapPhoto | SetHero):
        return []
    page = find_page(album, action.page)
    if isinstance(action, AddPhotos) and action.ceremony:
        if not any(photo.ceremony == action.ceremony for photo in photos):
            raise CannotApply(f"There are no {action.ceremony} photos in this album.")
        if action.ceremony != page.ceremony:
            raise CannotApply(f"Page {page.page} is a {page.ceremony} page. Choose another page.")

    by_id = {photo.id: photo for photo in photos}
    if action.search:
        ranked = rank_photos(action.search, ids, vectors, load_embedder())
        if isinstance(action, SetHero):
            return [photo_id for photo_id, _ in ranked]
        # Only photos that fit about as well as the best one. Otherwise the next best would be
        # used, which may show something else.
        close = ranked[0][1] - config.SEARCH_WINDOW if ranked else 0
        best = [by_id[photo_id] for photo_id, score in ranked if score >= close]
    else:
        best = photos

    used = {photo_id for other in album.pages for photo_id in other.photos}
    groups = {by_id[photo_id].repeat_group for photo_id in page.photos} - {None}
    usable = [
        photo
        for photo in best
        if photo.ceremony == page.ceremony
        and photo.id not in used
        and photo.repeat_group not in groups
    ]
    if action.search and not usable:
        raise CannotApply(explain_no_photo(best, album, page))
    return [photo.id for photo in sorted(usable, key=lambda photo: photo.is_spare)]


class ChatEditor:
    def __init__(
        self,
        database: Database,
        storage: Storage,
        load_embedder: Callable[[], Embedder],
        ai: AiClient,
    ) -> None:
        self.database = database
        self.storage = storage
        self.load_embedder = load_embedder
        self.ai = ai
        self._one_at_a_time = Lock()

    def answer(self, album_id: str, message: ChatMessage) -> ChatAnswer:
        """The same request ID always returns the first answer and changes nothing again."""
        with self._one_at_a_time:
            if saved := self.database.chat_answer(album_id, message.request_id):
                return saved
            answer, album = self._work(album_id, message)
            return self.database.save_chat(album_id, message.request_id, answer, album)

    def _work(self, album_id: str, message: ChatMessage) -> tuple[ChatAnswer, Album | None]:
        album = self.database.latest_album(album_id)
        embeddings = self.storage.read_embeddings(album_id)
        if album is None or embeddings is None:
            return ChatAnswer(changed=False, reply="Make the album first."), None
        photos = self.database.photos(album_id)
        question = f"{describe_album(album, photos, message.page)}\n\nMessage: {message.message}"
        try:
            action = self.ai.ask(config.TEXT_MODEL, config.CHAT_PROMPT, question, ChosenAction).root
            found = find_photos(action, album, photos, *embeddings, self.load_embedder)
            changed = apply_action(album, action, photos, found)
        except CannotApply as reason:
            return ChatAnswer(changed=False, reply=str(reason)), None
        except (AiUnavailable, BadAnswer) as error:
            log.warning("The message could not be understood: %s", error)
            reply = "I could not work that out just now. Your album is unchanged. Please try again."
            return ChatAnswer(changed=False, reply=reply), None
        reply = f"Done. Page {action.page} is updated."
        return ChatAnswer(changed=True, reply=reply, page=action.page), changed
