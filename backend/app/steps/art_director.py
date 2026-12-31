"""Step 8. The AI looks at a finished page, scores it, picks one fix and looks again."""

import logging
from collections.abc import Callable
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from app import config
from app.actions import CannotApply, apply_action, find_page, unused_photos
from app.ai_client import AiClient, AiUnavailable, BadAnswer
from app.models import Album, AlbumPage, Look, NoAction, Photo, Review
from app.steps.people import describe_faces

log = logging.getLogger(__name__)

Photograph = Callable[[AlbumPage], bytes]
SavePicture = Callable[[int, int, bytes], str]


class State(TypedDict):
    album: Album  # the version being looked at
    best: Album  # the best version so far
    best_score: int
    looks: list[Look]
    tried: list[str]
    review: Review | None
    finished: bool


def describe_page(
    page: AlbumPage, album: Album, photos: list[Photo], names: dict[int, list[str]]
) -> str:
    by_id = {photo.id: photo for photo in photos}

    def line(photo_id: int) -> str:
        photo = by_id[photo_id]
        shape = "wide" if photo.width >= photo.height else "tall"
        return f"photo {photo_id}: {shape}, {describe_faces(photo, names)}"

    size = {item.photo_id: item.box.w * item.box.h for item in page.placements}
    lines = [f"Page {page.page}, {page.ceremony}. The big photo is photo {page.photos[0]}."]
    lines += [f"On the page: {line(i)}, {size[i]:.0f} square inches" for i in page.photos]
    free = [p for p in unused_photos(album, photos) if p.ceremony == page.ceremony]
    lines += [f"Not used yet: {line(photo.id)}" for photo in free if not photo.is_spare]
    return "\n".join(lines)


def improve_page(
    album: Album,
    number: int,
    photos: list[Photo],
    ai: AiClient,
    photograph: Photograph,
    save_picture: SavePicture,
    names: dict[int, list[str]],
) -> tuple[Album, list[Look]]:
    """Look, score, fix and look again. Always returns the best version seen."""

    def look(state: State) -> dict:
        album, looks = state["album"], state["looks"]
        page = find_page(album, number)
        picture = photograph(page)
        question = describe_page(page, album, photos, names)
        if state["tried"]:
            question += "\nAlready tried, do not repeat: " + "; ".join(state["tried"])
        try:
            review = ai.ask(config.VISION_MODEL, config.REVIEW_PROMPT, question, Review, picture)
        except (AiUnavailable, BadAnswer) as error:
            log.warning("Page %s could not be reviewed: %s", number, error)
            return {"finished": True}

        name = save_picture(number, len(looks) + 1, picture)
        seen = Look(
            page=number,
            look=len(looks) + 1,
            score=review.score,
            reason=review.reason,
            fix="",
            picture=name,
        )
        better = review.score > state["best_score"]
        done = not better or review.score >= config.GOOD_SCORE or len(looks) + 1 >= config.MAX_LOOKS
        changes: dict = {"review": review, "looks": [*looks, seen], "finished": done}
        if better:
            changes |= {"best": album, "best_score": review.score}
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
