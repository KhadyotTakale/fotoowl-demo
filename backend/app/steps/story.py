"""Step 6. The LLM suggests the pages from text. Code checks the plan before using it."""

import logging
from statistics import median

from app import config
from app.ai_client import AiClient, AiUnavailable, BadAnswer
from app.checks import without_relations
from app.models import Ceremony, Photo, PlannedPage, StoryPlan
from app.steps.people import describe_faces

log = logging.getLogger(__name__)


def ceremony_order(photos: list[Photo]) -> list[Ceremony]:
    """Ceremonies by the time they started. File order is used when no time is known."""

    def start(ceremony: Ceremony) -> tuple:
        group = [photo for photo in photos if photo.ceremony == ceremony]
        times = [photo.taken_at for photo in group if photo.taken_at]
        return (0, min(times)) if times else (1, min(photo.id for photo in group))

    return sorted({photo.ceremony for photo in photos if photo.ceremony}, key=start)


def in_story_order(photos: list[Photo]) -> list[Photo]:
    order = ceremony_order(photos)
    return sorted(
        (photo for photo in photos if photo.ceremony),
        key=lambda photo: (order.index(photo.ceremony), photo.id),
    )


def describe(photo: Photo, usual_sharpness: float, names: dict[int, list[str]]) -> str:
    time = photo.taken_at.strftime("%H:%M") if photo.taken_at else "time unknown"
    shape = "wide" if photo.width >= photo.height else "tall"
    sharp = "sharp" if (photo.sharpness or 0) >= usual_sharpness else "a little soft"
    faces = describe_faces(photo, names)
    return f"photo {photo.id}: {photo.ceremony}, {time}, {faces}, {shape}, {sharp}"


def find_problems(plan: StoryPlan, photos: list[Photo]) -> list[str]:
    """Everything that is wrong with a plan, in words the LLM can act on."""
    kept = {photo.id: photo for photo in photos if not photo.is_spare}
    spares = {photo.id for photo in photos if photo.is_spare}
    problems: list[str] = []
    if not 1 <= len(plan.pages) <= config.MAX_PAGES:
        problems.append(f"The album must have 1 to {config.MAX_PAGES} pages.")

    used: set[int] = set()
    for number, page in enumerate(plan.pages, start=1):
        if not 1 <= len(page.photos) <= config.MAX_PHOTOS_ON_PAGE:
            problems.append(f"Page {number} must have 1 to {config.MAX_PHOTOS_ON_PAGE} photos.")
        if len(page.title) > config.MAX_TITLE_LENGTH:
            problems.append(f"The title of page {number} is too long.")
        for photo_id in page.photos:
            if photo_id in spares:
                problems.append(f"Photo {photo_id} is a spare.")
            elif photo_id not in kept:
                problems.append(f"Photo {photo_id} does not exist.")
            elif kept[photo_id].ceremony != page.ceremony:
                problems.append(f"Photo {photo_id} is not from {page.ceremony}.")
            if photo_id in used:
                problems.append(f"Photo {photo_id} is used twice.")
            used.add(photo_id)

    expected = ceremony_order(list(kept.values()))
    found = [
        page.ceremony
        for position, page in enumerate(plan.pages)
        if position == 0 or plan.pages[position - 1].ceremony != page.ceremony
    ]
    if found != expected:
        problems.append(f"The ceremonies must be in this order, once each: {', '.join(expected)}.")
    return problems


def without_guesses(plan: StoryPlan, known: set[str]) -> StoryPlan:
    """Drop titles that describe a photo, because the LLM never saw one. The page itself stays."""
    pages = [
        page.model_copy(update={"title": ""})
        if any(word in page.title.lower() for word in config.TITLE_WORDS_REFUSED)
        else page.model_copy(update={"title": without_relations(page.title, known)})
        for page in plan.pages
    ]
    return StoryPlan(pages=pages)


def simple_plan(photos: list[Photo]) -> StoryPlan:
    """No AI: photos in time order, spread over the pages. The big photo is the sharpest."""
    kept = in_story_order([photo for photo in photos if not photo.is_spare])
    pages = []
    for ceremony in ceremony_order(kept):
        group = [photo for photo in kept if photo.ceremony == ceremony]
        wanted = max(1, round(config.ALBUM_PAGES * len(group) / len(kept)))
        size = min(config.MAX_PHOTOS_ON_PAGE, -(-len(group) // wanted))
        for start in range(0, len(group), size):
            part = group[start : start + size]
            big = max(part, key=lambda photo: (bool(photo.faces), photo.sharpness or 0))
            rest = [photo.id for photo in part if photo.id != big.id]
            title = ceremony.capitalize() if start == 0 else ""
            pages.append(PlannedPage(ceremony=ceremony, title=title, photos=[big.id, *rest]))
    return StoryPlan(pages=pages[: config.MAX_PAGES])


def plan_story(
    photos: list[Photo], ai: AiClient, names: dict[int, list[str]]
) -> tuple[StoryPlan, bool]:
    """Returns the plan, and whether the AI made it."""
    kept = in_story_order([photo for photo in photos if not photo.is_spare])
    usual = median(photo.sharpness or 0 for photo in kept)
    question = f"Ceremonies in order: {', '.join(ceremony_order(kept))}\n"
    question += "\n".join(describe(photo, usual, names) for photo in kept)

    asked = question
    for _ in range(2):
        try:
            plan = ai.ask(config.TEXT_MODEL, config.STORY_PROMPT, asked, StoryPlan)
            problems = find_problems(plan, photos)
        except BadAnswer as error:
            problems = [str(error)]
        except AiUnavailable:
            break
        if not problems:
            known = {name for group in names.values() for name in group}
            return without_guesses(plan, known), True
        log.warning("The story plan was refused: %s", " ".join(problems))
        again = config.STORY_AGAIN.format(problems="\n".join(f"- {item}" for item in problems))
        asked = f"{question}\n\n{again}"
    return simple_plan(photos), False
