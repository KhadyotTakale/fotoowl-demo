"""Step 8. The AI looks at a finished page, scores it, picks one fix and looks again."""

import logging
from collections.abc import Callable
from itertools import combinations
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from app import config
from app.actions import CannotApply, apply_action, find_page, unused_photos
from app.ai_client import AiClient, AiUnavailable, BadAnswer
from app.checks import without_relations
from app.models import Album, AlbumPage, Box, Look, NoAction, Photo, Review
from app.steps.people import describe_faces

log = logging.getLogger(__name__)

Photograph = Callable[[AlbumPage], bytes]
SavePicture = Callable[[int, int, bytes], str]
Likeness = Callable[[int, int], float]  # how alike two photos are, by their numbers


class State(TypedDict):
    album: Album  # the version being looked at
    best: Album  # the best version so far
    best_score: int
    looks: list[Look]
    tried: list[str]
    review: Review | None
    finished: bool


def find_alike(page: AlbumPage, likeness: Likeness) -> list[tuple[int, int, float]]:
    """Pairs of photos on the page that look alike, the most alike first."""
    pairs = [(a, b, likeness(a, b)) for a, b in combinations(page.photos, 2)]
    return sorted((p for p in pairs if p[2] >= config.QUITE_ALIKE), key=lambda p: -p[2])


def points_for_variety(page: AlbumPage, likeness: Likeness) -> int:
    """The one question code can answer better than the AI: do photos look alike?"""
    alike = find_alike(page, likeness)
    if not alike:
        return 2
    return 0 if alike[0][2] >= config.ALMOST_THE_SAME else 1


def place(box: Box) -> str:
    middle = config.SPREAD_WIDTH / 2
    if box.x < middle < box.x + box.w:
        return "across the fold"
    return "left half" if box.x < middle else "right half"


def describe_page(
    page: AlbumPage,
    album: Album,
    photos: list[Photo],
    names: dict[int, list[str]],
    likeness: Likeness,
) -> str:
    by_id = {photo.id: photo for photo in photos}

    def line(photo_id: int) -> str:
        photo = by_id[photo_id]
        shape = "wide" if photo.width >= photo.height else "tall"
        return f"photo {photo_id}: {shape}, {describe_faces(photo, names)}"

    box = {item.photo_id: item.box for item in page.placements}
    lines = [
        f"Page {page.page}, {page.ceremony}. It has exactly {len(page.photos)} photo(s). "
        f"The big photo is photo {page.photos[0]}."
    ]
    lines += [
        f"On the page: {line(i)}, {place(box[i])}, {box[i].w:.0f} x {box[i].h:.0f} inches"
        for i in page.photos
    ]
    lines += [
        f"Photos {a} and {b} look {'almost the same' if x >= config.ALMOST_THE_SAME else 'alike'}."
        for a, b, x in find_alike(page, likeness)
    ]
    # A free photo that looks like one on the page would only bring the problem back.
    lines += [
        f"Not used yet: {line(photo.id)}"
        for photo in unused_photos(album, photos)
        if photo.ceremony == page.ceremony
        and not photo.is_spare
        and all(likeness(photo.id, i) < config.ALMOST_THE_SAME for i in page.photos)
    ]
    return "\n".join(lines)


def improve_page(
    album: Album,
    number: int,
    photos: list[Photo],
    ai: AiClient,
    photograph: Photograph,
    save_picture: SavePicture,
    names: dict[int, list[str]],
    likeness: Likeness,
) -> tuple[Album, list[Look]]:
    """Look, score, fix and look again. Always returns the best version seen."""
    known = {name for group in names.values() for name in group}

    def look(state: State) -> dict:
        album, looks = state["album"], state["looks"]
        page = find_page(album, number)
        picture = photograph(page)
        question = describe_page(page, album, photos, names, likeness)
        if state["tried"]:
            question += "\nAlready tried, do not repeat: " + "; ".join(state["tried"])
        try:
            review = ai.ask(config.VISION_MODEL, config.REVIEW_PROMPT, question, Review, picture)
        except (AiUnavailable, BadAnswer) as error:
            log.warning("Page %s could not be reviewed: %s", number, error)
            return {"finished": True}

        score = review.points + points_for_variety(page, likeness)
        name = save_picture(number, len(looks) + 1, picture)
        seen = Look(
            page=number,
            look=len(looks) + 1,
            score=score,
            reason=without_relations(review.reason, known) or config.NO_REASON,
            fix="",
            picture=name,
        )
        better = score > state["best_score"]
        done = not better or score >= config.GOOD_SCORE or len(looks) + 1 >= config.MAX_LOOKS
        changes: dict = {"review": review, "looks": [*looks, seen], "finished": done}
        if better:
            changes |= {"best": album, "best_score": score}
        return changes

    def fix(state: State) -> dict:
        action = state["review"].fix
        words = (
            "nothing" if isinstance(action, NoAction) else action.model_dump_json(exclude_none=True)
        )
        looks = [*state["looks"][:-1], state["looks"][-1].model_copy(update={"fix": words})]
        if words in state["tried"]:
            return {"looks": looks, "finished": True}
        try:
            if action.action != "no_action" and action.page != number:
                raise CannotApply("The fix was for another page.")
            fixed = apply_action(state["album"], action, photos)
        except CannotApply as reason:
            log.info("Page %s: the fix was refused: %s", number, reason)
            return {"looks": looks, "finished": True}
        return {"album": fixed, "looks": looks, "tried": [*state["tried"], words]}

    def next_step(state: State) -> str:
        return "stop" if state["finished"] else "go on"

    graph = StateGraph(State)
    graph.add_node("look", look)
    graph.add_node("fix", fix)
    graph.add_edge(START, "look")
    graph.add_conditional_edges("look", next_step, {"stop": END, "go on": "fix"})
    graph.add_conditional_edges("fix", next_step, {"stop": END, "go on": "look"})

    start: State = {
        "album": album,
        "best": album,
        "best_score": -1,
        "looks": [],
        "tried": [],
        "review": None,
        "finished": False,
    }
    end = graph.compile().invoke(start)
    looks = end["looks"]
    if looks:
        kept = max(looks, key=lambda item: (item.score, -item.look))
        looks = [item.model_copy(update={"kept": item.look == kept.look}) for item in looks]
    return end["best"], looks
