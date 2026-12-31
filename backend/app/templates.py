"""The Editorial page templates. All sizes are inches on a 36 x 12 spread, fold at 18."""

from dataclasses import dataclass

from app.models import Box


@dataclass(frozen=True)
class Slot:
    box: Box
    bleed: bool = False  # fills its place to the edge, so the photo is always cropped to fit


@dataclass(frozen=True)
class Template:
    name: str
    slots: tuple[Slot, ...]  # the first one is for the big photo
    text: Box


def framed(x: float, y: float, w: float, h: float) -> Slot:
    return Slot(Box(x=x, y=y, w=w, h=h))


def bleed(x: float, y: float, w: float, h: float) -> Slot:
    return Slot(Box(x=x, y=y, w=w, h=h), bleed=True)


def text(x: float, y: float, w: float, h: float) -> Box:
    return Box(x=x, y=y, w=w, h=h)


BASE: tuple[Template, ...] = (
    # One photo
    Template("full_left", (bleed(0, 0, 18, 12),), text(20.5, 7.6, 12, 3)),
    Template("panorama", (bleed(0, 0, 25, 12),), text(26.5, 7.6, 8, 3)),
    Template("tall_right", (bleed(18, 0, 8, 12),), text(2, 7.6, 12, 3)),
    Template("quiet", (framed(20, 1.5, 14, 9),), text(2, 7.6, 12, 3)),
    # Two photos
    Template("wide_and_tall", (bleed(0, 0, 18, 12), framed(26.5, 2, 5.4, 8)), text(20, 7.6, 6, 3)),
    Template(
        "wide_and_wide", (bleed(18, 0, 18, 12), framed(6.5, 1.5, 9, 6)), text(2, 8.6, 12, 2.4)
    ),
    Template("tall_and_tall", (bleed(18, 0, 8, 12), framed(28, 3.5, 5.4, 8)), text(2, 7.6, 12, 3)),
    Template("tall_and_wide", (bleed(10, 0, 8, 12), framed(21, 2, 12, 8)), text(1.5, 7.6, 7.5, 3)),
    # Three photos
    Template(
        "wide_and_two_tall",
        (bleed(0, 0, 18, 12), framed(20.5, 1.5, 4.8, 7.2), framed(25.9, 1.5, 4.8, 7.2)),
        text(20.5, 9.1, 12, 2),
    ),
    Template(
        "wide_and_two_wide",
        (bleed(18, 0, 18, 12), framed(8, 1.2, 7.2, 4.8), framed(8, 6.3, 7.2, 4.8)),
        text(1.2, 7.6, 6, 3),
    ),
    Template(
        "tall_and_two_wide",
        (bleed(10, 0, 8, 12), framed(21, 1.2, 7.2, 4.8), framed(21, 6.3, 7.2, 4.8)),
        text(1.5, 7.6, 7.5, 3),
    ),
    Template(
        "tall_and_two_tall",
        (bleed(10, 0, 8, 12), framed(21, 2, 5.4, 8), framed(27, 2, 5.4, 8)),
        text(1.5, 7.6, 7.5, 3),
    ),
    Template(
        "tall_and_a_pair",
        (bleed(10, 0, 8, 12), framed(20.5, 2, 5.4, 8), framed(26.5, 2, 7.5, 5)),
        text(1.5, 7.6, 7.5, 3),
    ),
    Template(
        "wide_and_a_pair",
        (bleed(0, 0, 18, 12), framed(20.5, 1.5, 4.8, 7.2), framed(25.9, 1.5, 8.1, 5.4)),
        text(20.5, 9.1, 12, 2),
    ),
    # Four photos
    Template(
        "wide_and_a_mix",
        (
            bleed(0, 0, 18, 12),
            framed(20.5, 1.5, 5.4, 8.1),
            framed(26.4, 1.5, 5.85, 3.9),
            framed(26.4, 5.7, 5.85, 3.9),
        ),
        text(20.5, 9.9, 12, 1.6),
    ),
    Template(
        "wide_and_three_wide",
        (
            bleed(0, 0, 18, 12),
            framed(20.5, 1.2, 9, 6),
            framed(20.5, 7.6, 4.35, 2.9),
            framed(25.15, 7.6, 4.35, 2.9),
        ),
        text(30.2, 7.6, 5, 3),
    ),
    Template(
        "wide_and_three_tall",
        (
            bleed(18, 0, 18, 12),
            framed(1.5, 1.5, 4.6, 6.9),
            framed(6.6, 1.5, 4.6, 6.9),
            framed(11.7, 1.5, 4.6, 6.9),
        ),
        text(1.5, 9, 12, 2),
    ),
    Template(
        "tall_and_three_tall",
        (
            bleed(10, 0, 8, 12),
            framed(20, 2.2, 4.6, 6.9),
            framed(25, 2.2, 4.6, 6.9),
            framed(30, 2.2, 4.6, 6.9),
        ),
        text(1.5, 7.6, 7.5, 3),
    ),
    Template(
        "tall_and_a_mix",
        (
            bleed(10, 0, 8, 12),
            framed(20, 2, 5.4, 8),
            framed(26, 2, 5.85, 3.9),
            framed(26, 6.1, 5.85, 3.9),
        ),
        text(1.5, 7.6, 7.5, 3),
    ),
)


def mirrored(template: Template) -> Template:
    def flip(box: Box) -> Box:
        return box.model_copy(update={"x": 36 - box.x - box.w})

    slots = tuple(Slot(flip(slot.box), slot.bleed) for slot in template.slots)
    return Template(f"{template.name}_mirrored", slots, flip(template.text))


TEMPLATES: tuple[Template, ...] = BASE + tuple(mirrored(template) for template in BASE)
