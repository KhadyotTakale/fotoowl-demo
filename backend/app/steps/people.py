"""Step 5b. Group faces that belong to the same person. The user gives each group a name."""

import numpy as np
from sklearn.cluster import DBSCAN

from app import config
from app.models import FaceRef, Person, Photo


def group_faces(refs: list[FaceRef], numbers: np.ndarray) -> list[Person]:
    """DBSCAN finds the groups by itself. A face that matches nobody is left out."""
    if len(refs) < 2:
        return []
    groups = DBSCAN(eps=config.FACE_DISTANCE, min_samples=2, metric="cosine").fit_predict(numbers)
    found = [
        [ref for ref, group in zip(refs, groups, strict=True) if group == number]
        for number in range(max(groups) + 1)
    ]
    found.sort(key=len, reverse=True)
    return [Person(id=number, faces=faces) for number, faces in enumerate(found, start=1)]


def still_fits(people: list[Person], refs: list[FaceRef]) -> bool:
    """True if saved people can be kept, with the names and corrections the user made."""
    known = {(ref.photo_id, ref.face) for ref in refs}
    return bool(people) and all(
        (ref.photo_id, ref.face) in known for person in people for ref in person.faces
    )


def name_person(people: list[Person], person_id: int, name: str) -> list[Person]:
    """Two groups with the same name are the same person, so they become one group."""
    chosen = find_person(people, person_id)
    same = [
        person
        for person in people
        if person.id != person_id and name and person.name.casefold() == name.casefold()
    ]
    faces = chosen.faces + [ref for person in same for ref in person.faces]
    joined = {person.id for person in same}
    return [
        Person(id=person.id, name=name, faces=faces) if person.id == person_id else person
        for person in people
        if person.id not in joined
    ]


def remove_face(people: list[Person], person_id: int, wrong: FaceRef) -> list[Person]:
    person = find_person(people, person_id)
    if wrong not in person.faces:
        raise KeyError(wrong.photo_id)
    faces = [ref for ref in person.faces if ref != wrong]
    changed = [
        old.model_copy(update={"faces": faces}) if old.id == person_id else old for old in people
    ]
    return [person for person in changed if person.faces]


def find_person(people: list[Person], person_id: int) -> Person:
    for person in people:
        if person.id == person_id:
            return person
    raise KeyError(person_id)


def names_in_photos(people: list[Person]) -> dict[int, list[str]]:
    """Photo number to the names of the people in it. People without a name are left out."""
    names: dict[int, list[str]] = {}
    for person in people:
        if person.name:
            for photo_id in sorted({ref.photo_id for ref in person.faces}):
                names.setdefault(photo_id, []).append(person.name)
    return names


def describe_faces(photo: Photo, names: dict[int, list[str]]) -> str:
    """For the LLM, such as "3 faces, with Bride and Mother"."""
    count = len(photo.faces)
    text = f"{count} face{'' if count == 1 else 's'}"
    known = names.get(photo.id)
    return f"{text}, with {' and '.join(known)}" if known else text
