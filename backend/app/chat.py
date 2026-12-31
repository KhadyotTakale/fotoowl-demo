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
    ActionRequest,
    AddPhotos,
    Album,
    AlbumPage,
    ChatAnswer,
    ChatMessage,
    Person,
    Photo,
    SetHero,
    SwapPhoto,
)
from app.steps.embed import Embedder
from app.steps.people import describe_faces, names_in_photos
from app.storage import Storage

log = logging.getLogger(__name__)


class ChosenAction(RootModel[Action]):
    """The one action the LLM may answer with."""


def describe_album(
    album: Album, photos: list[Photo], people: list[Person], current_page: int
) -> str:
    by_id = {photo.id: photo for photo in photos}
    names = names_in_photos(people)
    known = ", ".join(person.name for person in people if person.name)
    lines = [
        f"The user is looking at page {current_page}.",
        f"People the user named: {known or 'nobody yet'}",
        "The album:",
    ]
    for page in album.pages:
        shown = [f"{i} ({describe_faces(by_id[i], names)})" for i in page.photos]
        lines.append(
            f"page {page.page}, {page.ceremony}, title {page.title!r}: "
            f"big photo {shown[0]}, small photos {', '.join(shown[1:]) or 'none'}"
        )
    return "\n".join(lines)


def photos_with(wanted: list[str], photos: list[Photo], people: list[Person]) -> list[Photo]:
    """Only the photos that show all the wanted people."""
    for name in wanted:
        group = [person for person in people if person.name.casefold() == name.casefold()]
        if not group:
            raise CannotApply(f"I do not know who {name} is. Name them on the People page first.")
        shown = {ref.photo_id for person in group for ref in person.faces}
        photos = [photo for photo in photos if photo.id in shown]
    return photos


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
        return "I found no photo that fits."
    here = [photo for photo in best if photo.ceremony == page.ceremony]
    if not here:
        return f"That fits {best[0].ceremony}, but page {page.page} is a {page.ceremony} page."
    ids = {photo.id for photo in here}
    pages = [str(other.page) for other in album.pages if ids & set(other.photos)]
    if pages:
        return f"The photos that fit best are already on page {', '.join(pages)}."
    return "The photos that fit best are repeats of one on this page."


def find_photos(
    action: Action,
    album: Album,
    photos: list[Photo],
    people: list[Person],
    ids: list[int],
    vectors: np.ndarray,
    load_embedder: Callable[[], Embedder],
) -> list[int]:
    """Filter by ceremony and people, then rank by meaning. Spares come last."""
    if not isinstance(action, AddPhotos | SwapPhoto | SetHero):
        return []
    page = find_page(album, action.page)
    if isinstance(action, AddPhotos) and action.ceremony:
        if not any(photo.ceremony == action.ceremony for photo in photos):
            raise CannotApply(f"There are no {action.ceremony} photos in this album.")
        if action.ceremony != page.ceremony:
            raise CannotApply(f"Page {page.page} is a {page.ceremony} page. Choose another page.")

    by_id = {photo.id: photo for photo in photos}
    allowed = photos_with(action.people, photos, people)
    if action.search:
        ranked = rank_photos(action.search, ids, vectors, load_embedder())
        shown = {photo.id for photo in allowed}
        ranked = [(photo_id, score) for photo_id, score in ranked if photo_id in shown]
        if isinstance(action, SetHero):
            return [photo_id for photo_id, _ in ranked]
        # Only photos that fit about as well as the best one. Otherwise the next best would be
        # used, which may show something else.
        close = ranked[0][1] - config.SEARCH_WINDOW if ranked else 0
        best = [by_id[photo_id] for photo_id, score in ranked if score >= close]
    elif isinstance(action, SetHero):
        return [photo.id for photo in allowed] if action.people else []
    else:
        best = allowed

    used = {photo_id for other in album.pages for photo_id in other.photos}
    groups = {by_id[photo_id].repeat_group for photo_id in page.photos} - {None}
    usable = [
        photo
        for photo in best
        if photo.ceremony == page.ceremony
        and photo.id not in used
        and photo.repeat_group not in groups
    ]
    if (action.search or action.people) and not usable:
        raise CannotApply(explain_no_photo(best, album, page))
    if isinstance(action, SwapPhoto) and not action.search:
        # Go on from the current photo, so swapping again and again shows every photo.
        usable.sort(key=lambda photo: (photo.id <= action.photo_id, photo.id))
    return [photo.id for photo in sorted(usable, key=lambda photo: photo.is_spare)]


ChooseAction = Callable[[Album, list[Photo], list[Person]], Action]
DONE = {
    "add_photos": "Added to page {page}.",
    "remove_photo": "Removed from page {page}.",
    "swap_photo": "Swapped on page {page}.",
    "set_hero": "That is now the main photo of page {page}.",
    "make_bigger": "Made bigger on page {page}.",
    "simplify_page": "Page {page} has more space now.",
}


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
        """A typed change: the LLM picks the action."""

        def choose(album: Album, photos: list[Photo], people: list[Person]) -> Action:
            facts = describe_album(album, photos, people, message.page)
            question = f"{facts}\n\nMessage: {message.message}"
            return self.ai.ask(config.TEXT_MODEL, config.CHAT_PROMPT, question, ChosenAction).root

        return self._once(album_id, message.request_id, choose)

    def change(self, album_id: str, request: ActionRequest) -> ChatAnswer:
        """A change made by clicking: the action is known, so no AI is needed."""
        return self._once(album_id, request.request_id, lambda *_: request.action)

    def _once(self, album_id: str, request_id: str, choose: ChooseAction) -> ChatAnswer:
        """The same request ID always returns the first answer and changes nothing again."""
        with self._one_at_a_time:
            if saved := self.database.chat_answer(album_id, request_id):
                return saved
            answer, album = self._work(album_id, choose)
            return self.database.save_chat(album_id, request_id, answer, album)

    def _work(self, album_id: str, choose: ChooseAction) -> tuple[ChatAnswer, Album | None]:
        album = self.database.latest_album(album_id)
        embeddings = self.storage.read_embeddings(album_id)
        if album is None or embeddings is None:
            return ChatAnswer(changed=False, reply="Make the album first."), None
        photos = self.database.photos(album_id)
        people = self.database.people(album_id)
        try:
            action = choose(album, photos, people)
            found = find_photos(action, album, photos, people, *embeddings, self.load_embedder)
            changed = apply_action(album, action, photos, found)
        except CannotApply as reason:
            return ChatAnswer(changed=False, reply=str(reason)), None
        except (AiUnavailable, BadAnswer) as error:
            log.warning("The message could not be understood: %s", error)
            reply = "I could not work that out just now. Your album is unchanged. Please try again."
            return ChatAnswer(changed=False, reply=reply), None
        reply = DONE[action.action].format(page=action.page)
        return ChatAnswer(changed=True, reply=reply, page=action.page), changed
