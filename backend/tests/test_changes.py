"""Typed changes, undo and the art director, through the API."""

import json
import time
import zipfile
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path
from threading import Event

import pytest
from fastapi.testclient import TestClient
from helpers import FakeEmbedder, jpg, no_ai, zip_of
from PIL import Image

from app import config
from app.database import Database
from app.main import create_app
from app.models import AlbumPage


class Ai:
    """Answers the story, the chat and the review with prepared answers."""

    __name__ = "ai"

    def __init__(self) -> None:
        self.next_answers: list[object] = []
        self.questions: list[str] = []
        self.answer_with: Callable[..., str] | None = None

    def __call__(self, model: str, system: str, question: str, image: bytes | None) -> str:
        self.questions.append(question)
        if self.answer_with:
            return self.answer_with(model, system, question, image)
        if not self.next_answers:
            raise ConnectionError
        answer = self.next_answers.pop(0)
        return answer if isinstance(answer, str) else json.dumps(answer)


@contextmanager
def fake_camera(album_id: str, for_print: bool) -> Iterator[Callable[[AlbumPage], bytes]]:
    yield lambda page: jpg() if for_print else page.model_dump_json().encode()


STORY = {
    "pages": [
        {"ceremony": "haldi", "title": "Morning", "photos": [1, 2]},
        {"ceremony": "shaadi", "title": "Night", "photos": [5]},
    ]
}


@pytest.fixture
def ai() -> Ai:
    return Ai()


@pytest.fixture
def client(tmp_path: Path, ai: Ai) -> Iterator[TestClient]:
    app = create_app(tmp_path, FakeEmbedder, lambda image: [], (ai, no_ai), fake_camera)
    with TestClient(app) as client:
        yield client


def wait(client: TestClient, album_id: str) -> dict:
    for _ in range(200):
        status = client.get(f"/albums/{album_id}/status").json()
        if status["state"] != "running":
            return status
        time.sleep(0.02)
    raise AssertionError("The album did not finish")


@pytest.fixture
def album_id(client: TestClient, ai: Ai) -> str:
    """Photos 1 to 4 are haldi and 5 is shaadi. Page 1 shows 1 and 2, page 2 shows 5."""
    files = {f"{n}.jpg": jpg("haldi", f"2026:02:10 1{n}:00:00") for n in range(1, 5)}
    files["5.jpg"] = jpg("shaadi", "2026:02:10 19:00:00")
    sent = {"file": ("a.zip", zip_of(files))}
    album_id = client.post("/albums", files=sent).json()["album_id"]
    wait(client, album_id)
    ai.next_answers = [STORY]
    client.post(f"/albums/{album_id}/build")
    assert wait(client, album_id)["state"] == "ready"
    return album_id


def say(client: TestClient, album_id: str, words: str = "More", request: str = "r-0000001") -> dict:
    body = {"request_id": request, "message": words, "page": 1}
    return client.post(f"/albums/{album_id}/chat", json=body).json()


def pages(client: TestClient, album_id: str) -> list[list[int]]:
    return [page["photos"] for page in client.get(f"/albums/{album_id}").json()["pages"]]


ADD = {"action": "add_photos", "page": 1}


def test_a_message_changes_the_album_and_undo_brings_it_back(
    client: TestClient, ai: Ai, album_id: str
) -> None:
    ai.next_answers = [ADD]
    assert say(client, album_id) == {
        "changed": True,
        "reply": "Added to page 1.",
        "page": 1,
    }
    assert pages(client, album_id) == [[1, 2, 3], [5]]
    assert "looking at page 1" in ai.questions[-1]

    assert client.post(f"/albums/{album_id}/undo").status_code == 200
    assert pages(client, album_id) == [[1, 2], [5]]
    assert client.post(f"/albums/{album_id}/undo").status_code == 409


def test_the_same_request_twice_makes_one_change(client: TestClient, ai: Ai, album_id: str) -> None:
    ai.next_answers = [ADD, ADD]
    assert say(client, album_id) == say(client, album_id)
    assert pages(client, album_id) == [[1, 2, 3], [5]]
    assert len(ai.next_answers) == 1


@pytest.mark.parametrize(
    ("answer", "reply"),
    [
        ({**ADD, "ceremony": "reception"}, "There are no reception photos in this album."),
        ({**ADD, "ceremony": "shaadi"}, "Page 1 is a haldi page. Choose another page."),
        (
            {"action": "no_action", "reason": "I do not know her."},
            "I do not know her.",
        ),
        ({"action": "delete_album"}, "I could not work that out"),
        ("not json", "I could not work that out"),
    ],
)
def test_impossible_requests_change_nothing(
    client: TestClient, ai: Ai, album_id: str, answer: object, reply: str
) -> None:
    ai.next_answers = [answer]
    said = say(client, album_id)
    assert said["changed"] is False
    assert said["reply"].startswith(reply)
    assert client.get(f"/albums/{album_id}").json()["version"] == 1


def test_a_search_with_no_match_changes_nothing(
    client: TestClient, ai: Ai, album_id: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(config, "MIN_SEARCH_SIMILARITY", 2)
    monkeypatch.setattr(FakeEmbedder, "texts", lambda self, texts: [[1, 0, 0, 0, 0, 0]])
    ai.next_answers = [{**ADD, "search": "a dog"}]
    assert say(client, album_id)["reply"] == "I found no photo that fits."


GOOD = dict.fromkeys(
    (
        "strong_main_photo",
        "balance_and_space",
        "matching_light",
        "people_visible",
    ),
    2,
)
WEAK = dict.fromkeys(GOOD, 1)
NOTHING = {"action": "no_action", "reason": "Fine."}


def test_the_art_director_improves_the_album(client: TestClient, ai: Ai, album_id: str) -> None:
    fix = {"action": "remove_photo", "page": 1, "photo_id": 2}
    ai.next_answers = [
        {**WEAK, "reason": "Too alike.", "fix": fix},
        {**GOOD, "reason": "Calm.", "fix": NOTHING},
        {**GOOD, "reason": "Strong.", "fix": NOTHING},
    ]
    client.post(f"/albums/{album_id}/review")
    assert wait(client, album_id)["state"] == "ready"

    assert pages(client, album_id) == [[1], [5]]
    looks = client.get(f"/albums/{album_id}/reviews").json()
    assert [(look["page"], look["score"], look["kept"]) for look in looks] == [
        (1, 4, False),  # 4 points from the AI and 0 from code: the two photos look alike
        (1, 10, True),
        (2, 10, True),
    ]
    picture = client.get(f"/albums/{album_id}/reviews/{looks[0]['picture']}")
    assert picture.status_code == 200
    assert client.get(f"/albums/{album_id}/reviews/..%2Fupload.zip").status_code == 404


def test_the_album_stays_when_the_art_director_fails(
    client: TestClient, ai: Ai, album_id: str
) -> None:
    client.post(f"/albums/{album_id}/review")
    status = wait(client, album_id)
    assert status["state"] == "ready"
    assert "art director could not be reached" in status["error"]
    assert client.get(f"/albums/{album_id}").json()["version"] == 1


@pytest.mark.parametrize(
    ("likeness", "reply", "expected"),
    [
        # How well photos 1 to 5 fit the words. Page 1 shows 1 and 2, page 2 shows 5.
        ([0.1, 0.1, 0.5, 0.4, 0.1], "Added to page 1.", [1, 2, 3]),
        ([0.1, 0.1, 0.1, 0.4, 0.5], "That fits shaadi, but page 1 is a haldi page.", [1, 2]),
        ([0.5, 0.1, 0.4, 0.1, 0.1], "The photos that fit best are already on page 1.", [1, 2]),
    ],
)
def test_the_next_best_photo_is_not_passed_off_as_a_match(
    client: TestClient,
    ai: Ai,
    album_id: str,
    monkeypatch: pytest.MonkeyPatch,
    likeness: list[float],
    reply: str,
    expected: list[int],
) -> None:
    def ranked(*_: object) -> list[tuple[int, float]]:
        pairs = [(number, score) for number, score in enumerate(likeness, 1) if score >= 0.2]
        return sorted(pairs, key=lambda pair: -pair[1])

    monkeypatch.setattr("app.chat.rank_photos", ranked)
    ai.next_answers = [{**ADD, "search": "the sacred fire"}]
    assert say(client, album_id)["reply"] == reply
    assert pages(client, album_id)[0] == expected


def test_print_files_belong_to_the_album_as_it_is_now(
    client: TestClient, ai: Ai, album_id: str
) -> None:
    url = f"/albums/{album_id}/print"
    assert client.get(url).status_code == 404
    client.post(url)
    assert wait(client, album_id)["error"] is None

    with zipfile.ZipFile(BytesIO(client.get(url).content)) as archive:
        assert archive.namelist() == ["page-01.jpg", "page-02.jpg"]
        page = Image.open(BytesIO(archive.read("page-01.jpg")))
    assert page.info["dpi"] == (300, 300)
    assert client.post(url).json()["state"] == "ready"  # nothing to do again

    ai.next_answers = [ADD]
    say(client, album_id)
    assert client.get(url).status_code == 404


def test_photos_too_small_for_print_are_listed(client: TestClient, album_id: str) -> None:
    soft = client.get(f"/albums/{album_id}/print/soft-photos").json()
    assert {item["photo_id"] for item in soft} == {1, 2, 5}  # the test photos are 60 x 40
    assert all(item["dots_per_inch"] < 150 for item in soft)


def test_a_click_changes_the_album_without_an_ai(client: TestClient, ai: Ai, album_id: str) -> None:
    def click(number: int, **action: object) -> dict:
        body = {"request_id": f"click-{number:04}", "action": {"page": 1, **action}}
        return client.post(f"/albums/{album_id}/change", json=body).json()

    asked = len(ai.questions)
    assert (
        click(1, action="set_hero", photo_id=2)["reply"] == "That is now the main photo of page 1."
    )
    assert pages(client, album_id)[0] == [2, 1]

    # Swapping again and again goes through every photo that is not used yet.
    seen = []
    for number, current in enumerate((1, 3, 4), start=2):
        click(number, action="swap_photo", photo_id=current)
        seen.append(pages(client, album_id)[0][1])
    assert seen == [3, 4, 1]
    assert len(ai.questions) == asked


def test_the_art_directors_notes_go_away_with_its_changes(
    client: TestClient, ai: Ai, album_id: str
) -> None:
    fix = {"action": "remove_photo", "page": 1, "photo_id": 2}
    ai.next_answers = [
        {**WEAK, "reason": "Too alike.", "fix": fix},
        {**GOOD, "reason": "The bride and her mother glow. Calm.", "fix": NOTHING},
        {**GOOD, "reason": "Strong.", "fix": NOTHING},
    ]
    client.post(f"/albums/{album_id}/review")
    wait(client, album_id)
    reasons = [look["reason"] for look in client.get(f"/albums/{album_id}/reviews").json()]
    assert reasons == ["Too alike.", "Calm.", "Strong."]  # nobody said she is the mother

    ai.next_answers = [ADD]
    say(client, album_id)
    client.post(f"/albums/{album_id}/undo")  # only the typed change goes
    assert len(client.get(f"/albums/{album_id}/reviews").json()) == 3
    client.post(f"/albums/{album_id}/undo")
    assert client.get(f"/albums/{album_id}/reviews").json() == []


def test_a_correction_is_remembered_until_the_album_is_updated(
    client: TestClient, album_id: str
) -> None:
    def outdated() -> bool:
        return client.get(f"/albums/{album_id}/status").json()["outdated"]

    assert not outdated()
    client.patch(f"/albums/{album_id}/photos/1", json={"ceremony": "mehndi"})
    assert outdated()
    client.post(f"/albums/{album_id}/build")
    wait(client, album_id)
    assert not outdated()


def test_a_typed_change_never_claims_a_change_that_a_rebuild_replaced(
    tmp_path: Path, client: TestClient, ai: Ai, album_id: str
) -> None:
    database = Database(tmp_path / "app.db")

    def answer_during_a_rebuild(model: str, system: str, question: str, image: object) -> str:
        database.set_state(album_id, "running", step="build")
        return json.dumps(ADD)

    ai.answer_with = answer_during_a_rebuild
    said = say(client, album_id)
    assert said["changed"] is False
    assert "changed in another place" in said["reply"]
    assert pages(client, album_id) == [[1, 2], [5]]


def test_an_upload_does_not_wait_for_the_art_director(
    client: TestClient, ai: Ai, album_id: str
) -> None:
    go_on = Event()

    def slow(model: str, system: str, question: str, image: object) -> str:
        go_on.wait(10)
        return json.dumps({**GOOD, "reason": "Good.", "fix": NOTHING})

    ai.answer_with = slow
    client.post(f"/albums/{album_id}/review")
    sent = {"file": ("a.zip", zip_of({"1.jpg": jpg("haldi", "2026:02:10 10:00:00")}))}
    other = client.post("/albums", files=sent).json()["album_id"]
    assert wait(client, other)["state"] == "ready"
    assert client.get(f"/albums/{album_id}/status").json()["state"] == "running"
    go_on.set()
    assert wait(client, album_id)["state"] == "ready"


def test_the_users_albums_are_listed_newest_first(client: TestClient, album_id: str) -> None:
    sent = {"file": ("a.zip", zip_of({"1.jpg": jpg("haldi", "2026:02:10 10:00:00")}))}
    newest = client.post("/albums", files=sent).json()["album_id"]
    wait(client, newest)
    cards = client.get("/albums").json()
    assert [card["album_id"] for card in cards] == [newest, album_id]
    assert [(card["photos"], card["pages"]) for card in cards] == [(1, 0), (5, 2)]
    assert cards[0]["first_page"] is None
    assert cards[1]["first_page"]["photos"] == [1, 2]
