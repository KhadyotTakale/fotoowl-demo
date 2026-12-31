import json
from pathlib import Path

import pytest
from helpers import no_ai, photo

from app import config
from app.ai_client import AiClient
from app.database import Database
from app.models import Album, AlbumPage, Ceremony, Look, Photo
from app.steps.art_director import Likeness, improve_page
from app.steps.layout import make_page

PHOTOS: list[Photo] = [
    photo(number).model_copy(update={"ceremony": Ceremony.haldi}) for number in range(1, 7)
]
REMOVE_4 = {"action": "remove_photo", "page": 1, "photo_id": 4}
REMOVE_3 = {"action": "remove_photo", "page": 1, "photo_id": 3}
REMOVE_2 = {"action": "remove_photo", "page": 1, "photo_id": 2}


def review(score: int, fix: dict) -> str:
    names = [
        "strong_main_photo",
        "balance_and_space",
        "matching_light",
        "people_visible",
    ]
    left = score - 2  # code gives 2 points, because no photos look alike in these tests
    points = {name: min(2, max(0, left - 2 * place)) for place, name in enumerate(names)}
    return json.dumps({**points, "reason": "Because.", "fix": fix})


class Qwen:
    __name__ = "qwen"

    def __init__(self, *answers: str) -> None:
        self.answers = list(answers)
        self.questions: list[str] = []

    def __call__(self, model: str, system: str, question: str, image: bytes | None) -> str:
        assert model == config.VISION_MODEL and image
        self.questions.append(question)
        return self.answers.pop(0)


def different(first: int, second: int) -> float:
    return 0.5


def improve(
    folder: Path, asker: object, likeness: Likeness = different
) -> tuple[Album, Album, list[Look]]:
    album = Album(
        album_id="a1",
        planned_by="rules",
        pages=[make_page(1, Ceremony.haldi, "One", PHOTOS[:4])],
    )

    def photograph(page: AlbumPage) -> bytes:
        return page.model_dump_json().encode()

    ai = AiClient(Database(folder / "a.db"), asker, no_ai)
    best, looks = improve_page(
        album,
        1,
        PHOTOS,
        ai,
        photograph,
        lambda page, look, data: f"{page}-{look}.jpg",
        {2: ["Bride"]},
        likeness,
    )
    return album, best, looks


def scores(looks: list[Look]) -> list[tuple[int, bool]]:
    return [(look.score, look.kept) for look in looks]


def test_a_good_page_is_left_alone(tmp_path: Path) -> None:
    qwen = Qwen(review(8, REMOVE_4))
    before, best, looks = improve(tmp_path, qwen)
    assert best == before
    assert "photo 2: wide, 0 faces, with Bride" in qwen.questions[0]
    assert "exactly 4 photo(s)" in qwen.questions[0]
    assert "look alike" not in qwen.questions[0]
    assert scores(looks) == [(8, True)]


def test_a_better_version_is_kept(tmp_path: Path) -> None:
    qwen = Qwen(review(5, REMOVE_4), review(9, REMOVE_3))
    _, best, looks = improve(tmp_path, qwen)
    assert best.pages[0].photos == [1, 2, 3]
    assert scores(looks) == [(5, False), (9, True)]
    assert "remove_photo" in looks[0].fix
    assert "Already tried" in qwen.questions[1]


@pytest.mark.parametrize("second", [3, 5])
def test_a_page_that_is_not_better_is_thrown_away(tmp_path: Path, second: int) -> None:
    before, best, looks = improve(tmp_path, Qwen(review(5, REMOVE_4), review(second, REMOVE_3)))
    assert best == before
    assert scores(looks) == [(5, True), (second, False)]


def test_it_always_stops_after_three_looks(tmp_path: Path) -> None:
    qwen = Qwen(review(3, REMOVE_4), review(4, REMOVE_3), review(5, REMOVE_2), "never asked")
    _, best, looks = improve(tmp_path, qwen)
    assert scores(looks) == [(3, False), (4, False), (5, True)]
    assert best.pages[0].photos == [1, 2]


def test_a_repeated_or_impossible_fix_stops_the_loop(tmp_path: Path) -> None:
    _, best, looks = improve(tmp_path, Qwen(review(3, REMOVE_4), review(5, REMOVE_4)))
    assert best.pages[0].photos == [1, 2, 3]
    assert len(looks) == 2


def test_a_fix_for_another_page_is_refused(tmp_path: Path) -> None:
    before, best, looks = improve(tmp_path, Qwen(review(3, {**REMOVE_4, "page": 2})))
    assert best == before
    assert scores(looks) == [(3, True)]


@pytest.mark.parametrize("asker", [no_ai, Qwen("not json"), Qwen(review(3, {"action": "dance"}))])
def test_the_page_stays_when_the_ai_fails(tmp_path: Path, asker: object) -> None:
    before, best, looks = improve(tmp_path, asker)
    assert best == before
    assert looks == []


def test_a_bad_answer_later_keeps_the_best_so_far(tmp_path: Path) -> None:
    before, best, looks = improve(tmp_path, Qwen(review(4, REMOVE_4), "not json"))
    assert best == before
    assert scores(looks) == [(4, True)]


def test_code_decides_that_photos_look_alike(tmp_path: Path) -> None:
    def likeness(first: int, second: int) -> float:
        return 0.95 if {first, second} in ({3, 4}, {4, 6}) else 0.5

    # The AI gives both versions the same points, but code sees that the repeat is gone.
    qwen = Qwen(review(6, REMOVE_4), review(6, {"action": "no_action", "reason": "Good."}))
    _, best, looks = improve(tmp_path, qwen, likeness)
    assert "Photos 3 and 4 look almost the same." in qwen.questions[0]
    assert "Not used yet: photo 6" not in qwen.questions[0]
    assert best.pages[0].photos == [1, 2, 3]
    assert scores(looks)[0] == (4, False)
    assert looks[1].score == 6 and best.pages[0].photos == [1, 2, 3]
