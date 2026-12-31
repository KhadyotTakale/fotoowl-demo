import pytest
from helpers import photo
from pydantic import TypeAdapter

from app.actions import CannotApply, apply_action, size_of
from app.models import Action, Album, Ceremony, MakeBigger, Photo
from app.steps.layout import make_page

PHOTOS: list[Photo] = [
    photo(number).model_copy(update={"ceremony": Ceremony.haldi}) for number in range(1, 10)
]


def album() -> Album:
    """Page 1 has photos 1, 2 and 3. Page 2 has photo 4. The rest are unused."""
    pages = [
        make_page(1, Ceremony.haldi, "One", PHOTOS[0:3]),
        make_page(2, Ceremony.haldi, "Two", PHOTOS[3:4]),
    ]
    return Album(album_id="a1", planned_by="rules", pages=pages)


def act(found: list[int] | None = None, **action: object) -> list[int]:
    """Apply an action and return the photos of page 1. Checks the old album is unchanged."""
    before = album()
    copy = before.model_dump_json()
    after = apply_action(before, TypeAdapter(Action).validate_python(action), PHOTOS, found)
    assert before.model_dump_json() == copy
    assert after.pages[1] == before.pages[1]
    return after.pages[0].photos


def test_add_photos_uses_the_best_unused_matches() -> None:
    assert act([2, 7, 8], action="add_photos", page=1, search="fire") == [1, 2, 3, 7]


def test_add_photos_stops_at_four() -> None:
    assert act([7, 8, 9], action="add_photos", page=1, count=3) == [1, 2, 3, 7]


def test_remove_photo() -> None:
    assert act(action="remove_photo", page=1, photo_id=2) == [1, 3]


def test_swap_photo_by_number_or_by_search() -> None:
    assert act(action="swap_photo", page=1, photo_id=2, new_photo_id=9) == [1, 9, 3]
    assert act([4, 8], action="swap_photo", page=1, photo_id=2, search="fire") == [1, 8, 3]


def test_set_hero_by_number_or_by_search() -> None:
    assert act(action="set_hero", page=1, photo_id=3) == [3, 1, 2]
    assert act([9, 2], action="set_hero", page=1, search="fire") == [2, 1, 3]


def test_simplify_page_removes_the_last_photo() -> None:
    assert act(action="simplify_page", page=1) == [1, 2]


def test_make_bigger_gives_the_photo_more_room() -> None:
    before = album()
    smallest = min(before.pages[0].photos, key=lambda number: size_of(before.pages[0], number))
    action = MakeBigger(action="make_bigger", page=1, photo_id=smallest)
    after = apply_action(before, action, PHOTOS)
    assert size_of(after.pages[0], smallest) > size_of(before.pages[0], smallest)
    with pytest.raises(CannotApply, match="already as big"):
        apply_action(after, action, PHOTOS)


@pytest.mark.parametrize(
    ("action", "message"),
    [
        ({"action": "no_action", "reason": "No reception photos."}, "No reception photos"),
        ({"action": "simplify_page", "page": 7}, "no page 7"),
        ({"action": "remove_photo", "page": 1, "photo_id": 9}, "not on page 1"),
        ({"action": "remove_photo", "page": 2, "photo_id": 4}, "only photo"),
        ({"action": "add_photos", "page": 1}, "No unused photo"),
        ({"action": "swap_photo", "page": 1, "photo_id": 1, "new_photo_id": 4}, "no unused"),
        ({"action": "swap_photo", "page": 1, "photo_id": 1, "new_photo_id": 99}, "no unused"),
        ({"action": "set_hero", "page": 1, "photo_id": 1}, "already the big one"),
        ({"action": "set_hero", "page": 1, "search": "x"}, "No photo on this page"),
    ],
)
def test_impossible_actions_are_refused(action: dict, message: str) -> None:
    before = album()
    with pytest.raises(CannotApply, match=message):
        apply_action(before, TypeAdapter(Action).validate_python(action), PHOTOS)
