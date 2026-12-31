"""Apply one allowed action to an album. Used by the chat and by the art director.

Nothing here reads or writes files or the database, and the given album is never changed.
"""

from app import config
from app.models import (
    Action,
    AddPhotos,
    Album,
    AlbumPage,
    MakeBigger,
    NoAction,
    Photo,
    RemovePhoto,
    SetHero,
    SimplifyPage,
    SwapPhoto,
)
from app.steps.layout import make_page


class CannotApply(Exception):
    """The action is not possible. The message is shown to the user."""


def unused_photos(album: Album, photos: list[Photo]) -> list[Photo]:
    used = {photo_id for page in album.pages for photo_id in page.photos}
    return [photo for photo in photos if photo.id not in used]


def find_page(album: Album, number: int) -> AlbumPage:
    for page in album.pages:
        if page.page == number:
            return page
    raise CannotApply(f"There is no page {number}.")


def must_be_on(page: AlbumPage, photo_id: int) -> None:
    if photo_id not in page.photos:
        raise CannotApply(f"Photo {photo_id} is not on page {page.page}.")


def apply_action(
    album: Album, action: Action, photos: list[Photo], found: list[int] | None = None
) -> Album:
    """Returns a new album. `found` holds the photos that match a search, best first."""
    if isinstance(action, NoAction):
        raise CannotApply(action.reason)

    page = find_page(album, action.page)
    by_id = {photo.id: photo for photo in photos}
    free = {photo.id for photo in unused_photos(album, photos)}
    matches = [photo_id for photo_id in found or [] if photo_id in free]
    ids, grow = list(page.photos), None

    match action:
        case AddPhotos():
            room = config.MAX_PHOTOS_ON_PAGE - len(ids)
            if room == 0:
                raise CannotApply(f"Page {page.page} is full. Remove a photo first.")
            if not matches:
                raise CannotApply("No unused photo fits that request.")
            ids += matches[: min(action.count, room)]
        case RemovePhoto():
            must_be_on(page, action.photo_id)
            if len(ids) == 1:
                raise CannotApply("This is the only photo on the page.")
            ids.remove(action.photo_id)
        case SwapPhoto():
            must_be_on(page, action.photo_id)
            new = (
                action.new_photo_id
                if action.new_photo_id is not None
                else next(iter(matches), None)
            )
            if new is None or new not in free:
                raise CannotApply("There is no unused photo to swap in.")
            ids[ids.index(action.photo_id)] = new
        case SetHero():
            on_page = [photo_id for photo_id in found or [] if photo_id in ids]
            new = action.photo_id if action.photo_id is not None else next(iter(on_page), None)
            if new is None:
                raise CannotApply("No photo on this page fits that request.")
            must_be_on(page, new)
            if new == ids[0]:
                raise CannotApply("That photo is already the big one.")
            ids.remove(new)
            ids.insert(0, new)
        case MakeBigger():
            must_be_on(page, action.photo_id)
            grow = action.photo_id
        case SimplifyPage():
            if len(ids) == 1:
                raise CannotApply("The page already has only one photo.")
            ids.pop()

    new_page = make_page(
        page.page, page.ceremony, page.title, [by_id[photo_id] for photo_id in ids], grow=grow
    )
    if new_page.photos != ids:
        raise CannotApply("Those photos do not fit together without cutting a face.")
    if grow is not None and size_of(new_page, grow) <= size_of(page, grow) + 0.01:
        raise CannotApply("That photo is already as big as this page allows.")
    pages = [new_page if old.page == page.page else old for old in album.pages]
    return album.model_copy(update={"pages": pages}, deep=True)


def size_of(page: AlbumPage, photo_id: int) -> float:
    return sum(item.box.w * item.box.h for item in page.placements if item.photo_id == photo_id)
