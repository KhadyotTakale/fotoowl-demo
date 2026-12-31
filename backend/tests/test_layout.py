from itertools import product

import pytest
from helpers import photo
from PIL import Image

from app import config
from app.models import Box, Photo
from app.steps.clean import main_colour
from app.steps.layout import FOLD, crop_to_fill, layout_page
from app.templates import TEMPLATES


def make(photo_id: int, tall: bool = False, faces: tuple[tuple, ...] = ()) -> Photo:
    size = {"width": 400, "height": 600} if tall else {"width": 600, "height": 400}
    boxes = [Box(x=x, y=y, w=w, h=h) for x, y, w, h in faces]
    return photo(photo_id).model_copy(update={**size, "faces": boxes})


FACES = [(), ((0.4, 0.2, 0.2, 0.3),), ((0.0, 0.0, 0.1, 0.1), (0.9, 0.9, 0.1, 0.1))]


def test_templates_stay_on_the_page_and_do_not_overlap() -> None:
    for template in TEMPLATES:
        boxes = [slot.box for slot in template.slots] + [template.text]
        for box in boxes:
            assert box.x >= 0 and box.x + box.w <= config.SPREAD_WIDTH, template.name
            assert box.y >= 0 and box.y + box.h <= config.SPREAD_HEIGHT, template.name
        for i, a in enumerate(boxes):
            for b in boxes[i + 1 :]:
                apart = a.x + a.w <= b.x or b.x + b.w <= a.x or a.y + a.h <= b.y or b.y + b.h <= a.y
                assert apart, template.name


@pytest.mark.parametrize("count", [1, 2, 3, 4])
def test_no_face_is_cut_or_on_the_fold(count: int) -> None:
    for shapes in product([False, True], repeat=count):
        for faces in product(FACES, repeat=count):
            photos = [
                make(n, tall, found)
                for n, (tall, found) in enumerate(zip(shapes, faces, strict=True), 1)
            ]
            _, placements, used = layout_page(photos)
            assert used == [item.id for item in photos][: len(used)]
            for item in placements:
                box, crop = item.box, item.crop
                for face in photos[item.photo_id - 1].faces:
                    assert crop.x - 1e-9 <= face.x and face.x + face.w <= crop.x + crop.w + 1e-9
                    assert crop.y - 1e-9 <= face.y and face.y + face.h <= crop.y + crop.h + 1e-9
                    left = box.x + (face.x - crop.x) / crop.w * box.w
                    right = left + face.w / crop.w * box.w
                    assert right <= FOLD + 1e-9 or left >= FOLD - 1e-9


def test_photos_are_never_stretched() -> None:
    for tall in (False, True):
        item = make(1, tall)
        _, placements, _ = layout_page([item])
        box, crop = placements[0].box, placements[0].crop
        shown = crop.w * item.width / (crop.h * item.height)
        assert shown == pytest.approx(box.w / box.h)


def test_a_crop_that_would_cut_a_face_is_refused() -> None:
    wide = make(1, faces=((0.0, 0.4, 0.1, 0.1), (0.9, 0.4, 0.1, 0.1)))
    assert crop_to_fill(wide, Box(x=0, y=0, w=8, h=12)) is None


def test_fewer_photos_are_used_when_no_template_passes(monkeypatch: pytest.MonkeyPatch) -> None:
    single = [template for template in TEMPLATES if len(template.slots) == 1]
    monkeypatch.setattr("app.steps.layout.TEMPLATES", single)
    assert layout_page([make(1), make(2), make(3)])[2] == [1]


def test_the_same_template_is_avoided_twice_in_a_row() -> None:
    first = layout_page([make(1)])[0].name
    assert layout_page([make(1)], avoid=first)[0].name != first


def test_the_colour_is_dark_enough_to_read() -> None:
    red, green, blue = bytes.fromhex(main_colour(Image.new("RGB", (9, 9), "yellow"))[1:])
    assert max(red, green, blue) < 120
