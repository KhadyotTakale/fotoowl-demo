"""Step 7. Code chooses a template that cuts no face and keeps faces off the fold."""

from itertools import permutations

from app import config
from app.models import AlbumPage, Box, Ceremony, Photo, Placement
from app.templates import TEMPLATES, Slot, Template

WHOLE = Box(x=0, y=0, w=1, h=1)
FOLD = config.SPREAD_WIDTH / 2


def keep_inside(size: float, low: float, high: float) -> float | None:
    """Where a crop of this size starts so that low to high stays inside, near the middle."""
    if high - low > size:
        return None
    wanted = (low + high) / 2 - size / 2
    return min(max(wanted, high - size, 0), low, 1 - size)


def padded(face: Box) -> Box:
    pad_x, pad_y = face.w * config.FACE_PADDING, face.h * config.FACE_PADDING
    left, top = max(face.x - pad_x, 0), max(face.y - pad_y, 0)
    right, bottom = min(face.x + face.w + pad_x, 1), min(face.y + face.h + pad_y, 1)
    return Box(x=left, y=top, w=right - left, h=bottom - top)


def crop_to_fill(photo: Photo, slot: Box) -> Box | None:
    """The part of the photo that fills the slot without cutting a face."""
    photo_shape, slot_shape = photo.width / photo.height, slot.w / slot.h
    width, height = min(1, slot_shape / photo_shape), min(1, photo_shape / slot_shape)
    faces = [padded(face) for face in photo.faces] or [Box(x=0.5, y=0.45, w=0, h=0)]
    x = keep_inside(width, min(f.x for f in faces), max(f.x + f.w for f in faces))
    y = keep_inside(height, min(f.y for f in faces), max(f.y + f.h for f in faces))
    return None if x is None or y is None else Box(x=x, y=y, w=width, h=height)


def fit_whole(photo: Photo, slot: Box) -> Box:
    """A smaller box inside the slot that shows the whole photo."""
    shape = photo.width / photo.height
    width, height = min(slot.w, slot.h * shape), min(slot.h, slot.w / shape)
    return Box(x=slot.x, y=slot.y + slot.h - height, w=width, h=height)


def face_on_fold(photo: Photo, placement: Placement) -> bool:
    box, crop = placement.box, placement.crop
    for face in photo.faces:
        left = box.x + (face.x - crop.x) / crop.w * box.w
        right = left + face.w / crop.w * box.w
        if left < FOLD + config.FOLD_MARGIN and right > FOLD - config.FOLD_MARGIN:
            # A photo that ends at the fold is only at risk if the face touches that edge.
            if box.x < FOLD < box.x + box.w or min(abs(left - FOLD), abs(right - FOLD)) < 0.05:
                return True
    return False


def place(photo: Photo, slot: Slot) -> tuple[Placement, float] | None:
    """Put one photo in one slot. Returns how well it fits, from 0 to 1."""
    crop = crop_to_fill(photo, slot.box)
    if crop and (slot.bleed or crop.w * crop.h >= config.MIN_KEPT):
        placement, fit = Placement(photo_id=photo.id, box=slot.box, crop=crop), crop.w * crop.h
    elif not slot.bleed:
        box = fit_whole(photo, slot.box)
        placement = Placement(photo_id=photo.id, box=box, crop=WHOLE)
        fit = box.w * box.h / (slot.box.w * slot.box.h)
    else:
        return None
    return None if face_on_fold(photo, placement) else (placement, fit)


def try_template(
    template: Template, photos: list[Photo], grow: int | None = None
) -> tuple[list[Placement], float] | None:
    """The best way to put these photos in this template, with its score."""
    big = place(photos[0], template.slots[0])
    if big is None:
        return None
    best: tuple[list[Placement], float] | None = None
    for order in permutations(photos[1:]):
        rest = [place(photo, slot) for photo, slot in zip(order, template.slots[1:], strict=True)]
        if any(item is None for item in rest):
            continue
        placed = [big, *rest]
        fit = sum(item[1] for item in placed) / len(placed)
        areas = [item[0].box.w * item[0].box.h for item in placed]
        page = config.SPREAD_WIDTH * config.SPREAD_HEIGHT
        empty = 1 - sum(areas) / page
        if grow is not None:  # then only the room for this photo counts
            score = sum(p.box.w * p.box.h for p, _ in placed if p.photo_id == grow)
        else:
            score = 2 * fit + 1.5 * big[1] + areas[0] / page - abs(empty - config.IDEAL_EMPTY)
        if best is None or score > best[1]:
            best = [item[0] for item in placed], score
    return best


def layout_page(
    photos: list[Photo], avoid: str | None = None, grow: int | None = None
) -> tuple[Template, list[Placement], list[int]]:
    """Choose the best template. If none passes, use fewer photos.

    With grow, the template that gives that photo the most room wins.
    """
    for count in range(len(photos), 0, -1):
        chosen = photos[:count]
        options = []
        for template in TEMPLATES:
            if len(template.slots) != count or not (found := try_template(template, chosen, grow)):
                continue
            placements, score = found
            options.append((score - (0.6 if template.name == avoid else 0), template, placements))
        if options:
            _, template, placements = max(options, key=lambda option: option[0])
            return template, placements, [photo.id for photo in chosen]
    raise ValueError("A page needs at least one photo")


def make_page(
    number: int,
    ceremony: Ceremony,
    title: str,
    photos: list[Photo],
    avoid: str | None = None,
    grow: int | None = None,
) -> AlbumPage:
    template, placements, used = layout_page(photos, avoid, grow)
    return AlbumPage(
        page=number,
        ceremony=ceremony,
        title=title,
        template=template.name,
        photos=used,
        placements=placements,
        text=template.text,
        colour=photos[0].colour,
    )
