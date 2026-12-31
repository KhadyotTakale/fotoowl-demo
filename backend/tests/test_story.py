from pathlib import Path
from unittest.mock import Mock

from helpers import photo

from app.ai_client import AiClient
from app.database import Database
from app.models import Ceremony, Photo, StoryPlan
from app.steps.story import find_problems, plan_story, simple_plan, without_guesses


def sample() -> list[Photo]:
    """Photos 1 to 6 are haldi, 7 to 12 are shaadi, and 6 is a spare."""
    photos = [photo(number, f"{9 + number}:00:00") for number in range(1, 13)]
    for item in photos:
        item.ceremony = Ceremony.haldi if item.id <= 6 else Ceremony.shaadi
        item.is_spare = item.id == 6
    return photos


def plan(*pages: tuple[str, list[int]]) -> StoryPlan:
    return StoryPlan.model_validate(
        {"pages": [{"ceremony": name, "title": "", "photos": ids} for name, ids in pages]}
    )


def problems(*pages: tuple[str, list[int]]) -> str:
    return " ".join(find_problems(plan(*pages), sample()))


def test_a_good_plan_has_no_problems() -> None:
    assert problems(("haldi", [1, 2]), ("haldi", [3]), ("shaadi", [7, 8, 9, 10])) == ""


def test_every_kind_of_mistake_is_found() -> None:
    good = ("shaadi", [7])
    assert "99 does not exist" in problems(("haldi", [99]), good)
    assert "6 is a spare" in problems(("haldi", [6]), good)
    assert "1 is used twice" in problems(("haldi", [1]), ("haldi", [1]), good)
    assert "must have 1 to 4 photos" in problems(("haldi", [1, 2, 3, 4, 5]), good)
    assert "must have 1 to 4 photos" in problems(("haldi", []), good)
    assert "8 is not from haldi" in problems(("haldi", [8]), good)
    assert "in this order" in problems(good, ("haldi", [1]))
    assert "in this order" in problems(("haldi", [1]))
    assert "in this order" in problems(("haldi", [1]), good, ("haldi", [2]))


def test_the_simple_plan_follows_every_rule() -> None:
    made = simple_plan(sample())
    assert find_problems(made, sample()) == []
    assert sum(len(page.photos) for page in made.pages) == 11


class Asker:
    __name__ = "asker"

    def __init__(self, *plans: StoryPlan) -> None:
        self.answers = [item.model_dump_json() for item in plans]
        self.questions: list[str] = []

    def __call__(self, model: str, system: str, question: str, image: bytes | None) -> str:
        self.questions.append(question)
        return self.answers.pop(0)


BAD = plan(("haldi", [99]), ("shaadi", [7]))
GOOD = plan(("haldi", [1, 2]), ("shaadi", [7]))


def test_a_bad_plan_is_explained_and_asked_again(tmp_path: Path) -> None:
    asker = Asker(BAD, GOOD)
    made, by_ai = plan_story(sample(), AiClient(Database(tmp_path / "a.db"), asker, asker), {})
    assert (made, by_ai) == (GOOD, True)
    assert "Photo 99 does not exist" in asker.questions[1]


def test_two_bad_plans_lead_to_the_simple_plan(tmp_path: Path) -> None:
    worse = plan(("haldi", [98]), ("shaadi", [7]))
    asker = Asker(BAD, worse)
    made, by_ai = plan_story(sample(), AiClient(Database(tmp_path / "a.db"), asker, asker), {})
    assert (made, by_ai) == (simple_plan(sample()), False)


def test_the_ai_gets_text_without_file_names_or_spares(tmp_path: Path) -> None:
    asker = Asker(GOOD)
    plan_story(sample(), AiClient(Database(tmp_path / "a.db"), asker, asker), {})
    question = asker.questions[0]
    assert "photo 1: haldi, 10:00, 0 faces, wide, sharp" in question
    assert "photo 6:" not in question
    assert ".jpg" not in question


def test_the_llm_sees_the_names_the_user_gave(tmp_path: Path) -> None:
    asker = Mock(side_effect=ConnectionError)
    asker.__name__ = "asker"
    plan_story(sample(), AiClient(Database(tmp_path / "a.db"), asker, asker), {1: ["Bride"]})
    assert "photo 1: haldi, 10:00, 0 faces, with Bride, wide, sharp" in asker.call_args.args[2]


def test_a_title_that_guesses_what_a_photo_shows_is_dropped() -> None:
    plan = StoryPlan.model_validate(
        {
            "pages": [
                {"ceremony": "haldi", "title": "Quiet Bride Smile", "photos": [1]},
                {"ceremony": "haldi", "title": "Golden morning", "photos": [2]},
            ]
        }
    )
    cleaned = without_guesses(plan, set())
    assert [page.title for page in cleaned.pages] == ["", "Golden morning"]
    assert [page.photos for page in cleaned.pages] == [[1], [2]]
