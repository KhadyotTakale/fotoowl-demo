from helpers import photo

from app.models import Ceremony, Photo
from app.steps.ceremony import decide_ceremonies

UNSURE = {"mehndi": 0.40, "haldi": 0.35}


def answers(photos: list[Photo]) -> list[tuple]:
    return [(p.ceremony, p.ceremony_source, p.needs_review) for p in decide_ceremonies(photos)]


def test_a_clear_photo_uses_its_own_score() -> None:
    assert answers([photo(1, "10:00:00", haldi=0.8)]) == [("haldi", "clip", False)]


def test_an_unsure_photo_takes_the_nearest_confident_one() -> None:
    photos = [
        photo(1, "10:00:00", shaadi=0.9),
        photo(2, "10:08:00", **UNSURE),
        photo(3, "10:10:00", haldi=0.9),
    ]
    assert answers(photos)[1] == ("haldi", "time", False)


def test_an_unsure_photo_with_no_close_neighbour_needs_review() -> None:
    photos = [photo(1, "10:00:00", haldi=0.9), photo(2, "10:11:00", **UNSURE)]
    assert answers(photos)[1] == ("mehndi", "clip", True)


def test_unsure_neighbours_do_not_count() -> None:
    photos = [photo(1, "10:00:00", **UNSURE), photo(2, "10:01:00", **UNSURE)]
    assert all(needs_review for _, _, needs_review in answers(photos))


def test_a_missing_time_uses_both_neighbours_in_file_order() -> None:
    agree = [photo(1, haldi=0.9), photo(2, **UNSURE), photo(3, haldi=0.9)]
    differ = [photo(1, haldi=0.9), photo(2, **UNSURE), photo(3, shaadi=0.9)]
    assert answers(agree)[1] == ("haldi", "time", False)
    assert answers(differ)[1] == ("mehndi", "clip", True)


def test_a_users_choice_wins_and_helps_its_neighbours() -> None:
    chosen = photo(1, "10:00:00", haldi=0.9)
    chosen.ceremony, chosen.ceremony_source = Ceremony.bidaai, "user"
    photos = [chosen, photo(2, "10:01:00", **UNSURE)]
    assert answers(photos) == [("bidaai", "user", False), ("bidaai", "time", False)]


def test_the_time_rule_can_be_turned_off() -> None:
    photos = [photo(1, "10:00:00", haldi=0.9), photo(2, "10:01:00", **UNSURE)]
    assert decide_ceremonies(photos, use_time=False)[1].needs_review
