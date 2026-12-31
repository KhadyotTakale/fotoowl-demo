from pathlib import Path

import pytest
from helpers import no_ai
from pydantic import BaseModel

from app.ai_client import AiClient, AiUnavailable, BadAnswer
from app.database import Database


class Colour(BaseModel):
    name: str


class Asker:
    __name__ = "asker"

    def __init__(self, *answers: str) -> None:
        self.answers = list(answers)
        self.calls = 0

    def __call__(self, *question: object) -> str:
        self.calls += 1
        return self.answers.pop(0)


@pytest.fixture
def database(tmp_path: Path) -> Database:
    return Database(tmp_path / "app.db")


def test_the_same_question_twice_makes_one_request(database: Database) -> None:
    asker = Asker('{"name": "red"}')
    ai = AiClient(database, asker, no_ai)
    assert ai.ask("m", "s", "q", Colour) == ai.ask("m", "s", "q", Colour) == Colour(name="red")
    assert asker.calls == 1


def test_a_different_picture_is_a_different_question(database: Database) -> None:
    ai = AiClient(database, Asker('{"name": "red"}', '{"name": "blue"}'), no_ai)
    assert ai.ask("m", "s", "q", Colour, b"1").name == "red"
    assert ai.ask("m", "s", "q", Colour, b"2").name == "blue"


def test_the_backup_is_used_when_the_first_ai_fails(database: Database) -> None:
    ai = AiClient(database, no_ai, Asker('{"name": "green"}'))
    assert ai.ask("m", "s", "q", Colour).name == "green"


def test_no_ai_at_all(database: Database) -> None:
    with pytest.raises(AiUnavailable):
        AiClient(database, no_ai, no_ai).ask("m", "s", "q", Colour)


def test_a_bad_answer_is_refused_and_not_saved(database: Database) -> None:
    ai = AiClient(database, Asker("not json", '{"name": "red"}'), no_ai)
    with pytest.raises(BadAnswer):
        ai.ask("m", "s", "q", Colour)
    assert ai.ask("m", "s", "q", Colour).name == "red"
