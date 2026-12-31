"""Grouping, naming, joining and removing faces."""

from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from helpers import FakeEmbedder, jpg, no_ai, photo, zip_of
from PIL import Image

from app.actions import CannotApply
from app.chat import photos_with
from app.main import create_app
from app.models import Box, FaceRef, Person
from app.steps.faces import FoundFace
from app.steps.people import group_faces, name_person, names_in_photos, remove_face

BRIDE, MOTHER, GUEST = np.eye(3, 128)


def ref(photo_id: int, face: int = 0) -> FaceRef:
    return FaceRef(photo_id=photo_id, face=face)


def test_the_same_person_is_grouped_and_a_stranger_is_left_out() -> None:
    refs = [ref(1), ref(1, 1), ref(2), ref(3), ref(3, 1), ref(4)]
    turned = BRIDE + 0.3 * GUEST  # the same person, looking a little different
    numbers = np.array([BRIDE, MOTHER, turned, BRIDE, MOTHER, GUEST])
    people = group_faces(refs, numbers)
    assert [person.faces for person in people] == [[ref(1), ref(2), ref(3)], [ref(1, 1), ref(3, 1)]]


def test_no_faces_or_one_face_gives_no_people() -> None:
    assert group_faces([], np.array([])) == []
    assert group_faces([ref(1)], np.array([BRIDE])) == []


PEOPLE = [
    Person(id=1, name="Bride", faces=[ref(1), ref(2)]),
    Person(id=2, faces=[ref(2, 1), ref(3)]),
    Person(id=3, faces=[ref(4), ref(5)]),
]


def test_the_same_name_joins_two_groups_and_keeps_every_face() -> None:
    joined = name_person(PEOPLE, 3, "bride")
    assert [person.id for person in joined] == [2, 3]
    assert joined[1].faces == [ref(4), ref(5), ref(1), ref(2)]
    assert names_in_photos(joined) == {1: ["bride"], 2: ["bride"], 4: ["bride"], 5: ["bride"]}


def test_groups_without_a_name_are_never_joined() -> None:
    assert name_person(PEOPLE, 2, "") == PEOPLE


def test_a_wrong_face_can_be_removed_and_an_empty_group_goes_away() -> None:
    once = remove_face(PEOPLE, 3, ref(4))
    assert once[2].faces == [ref(5)]
    assert [person.id for person in remove_face(once, 3, ref(5))] == [1, 2]
    with pytest.raises(KeyError):
        remove_face(PEOPLE, 1, ref(9))


def test_a_search_for_people_needs_all_of_them_and_known_names() -> None:
    people = name_person(PEOPLE, 2, "Mother")
    photos = [photo(number) for number in range(1, 6)]
    assert [p.id for p in photos_with(["bride", "Mother"], photos, people)] == [2]
    with pytest.raises(CannotApply, match="I do not know who Uncle is"):
        photos_with(["Uncle"], photos, people)


def test_names_through_the_api_stay_after_a_rerun(tmp_path: Path) -> None:
    box = Box(x=0.2, y=0.2, w=0.4, h=0.4)

    def two_faces(image: Image.Image) -> list[FoundFace]:
        return [FoundFace(box, BRIDE), FoundFace(box, MOTHER), FoundFace(box)]

    app = create_app(tmp_path, FakeEmbedder, two_faces, (no_ai, no_ai))
    files = {f"{n}.jpg": jpg("haldi", f"2026:02:10 1{n}:00:00") for n in range(1, 4)}
    with TestClient(app) as client:
        sent = {"file": ("a.zip", zip_of(files))}
        url = f"/albums/{client.post('/albums', files=sent).json()['album_id']}"
        app.state.worker.submit(lambda: None).result(timeout=10)

        people = client.get(f"{url}/people").json()
        assert [len(person["faces"]) for person in people] == [3, 3]
        assert client.get(f"{url}/photos/1/faces/1").headers["content-type"] == "image/jpeg"
        assert client.get(f"{url}/photos/1/faces/9").status_code == 404

        client.patch(f"{url}/people/2", json={"name": "  Mother\n of the bride "})
        client.delete(f"{url}/people/2/faces/1/1")
        assert client.patch(f"{url}/people/9", json={"name": "A"}).status_code == 404
        assert client.patch(f"{url}/people/1", json={"name": "x" * 31}).status_code == 422

        client.post(f"{url}/rerun?from_step=clean")
        app.state.worker.submit(lambda: None).result(timeout=10)
        after = client.get(f"{url}/people").json()
        assert [(p["name"], len(p["faces"])) for p in after] == [
            ("", 3),
            ("Mother of the bride", 2),
        ]
