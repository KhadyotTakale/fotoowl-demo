import numpy as np
from helpers import photo

from app.models import Photo
from app.steps.repeats import find_repeats


def alike(similarity: float, count: int = 2) -> np.ndarray:
    """Vectors where every pair has the same similarity."""
    wanted = np.full((count, count), similarity)
    np.fill_diagonal(wanted, 1)
    return np.linalg.cholesky(wanted)


def spares(photos: list[Photo], vectors: np.ndarray) -> list[int]:
    return [item.id for item in find_repeats(photos, vectors) if item.is_spare]


def test_similar_and_close_in_time_keeps_the_sharpest() -> None:
    photos = [photo(1, "10:00:00", sharpness=5), photo(2, "10:00:03", sharpness=9)]
    result = find_repeats(photos, alike(0.97))
    assert [item.is_spare for item in result] == [True, False]
    assert [item.repeat_group for item in result] == [1, 1]


def test_similar_but_far_apart_in_time_keeps_both() -> None:
    assert spares([photo(1, "10:00:00"), photo(2, "10:20:00")], alike(0.99)) == []


def test_close_in_time_but_different_keeps_both() -> None:
    assert spares([photo(1, "10:00:00"), photo(2, "10:00:03")], alike(0.80)) == []


def test_three_in_a_row_leave_one() -> None:
    photos = [photo(1, "10:00:00"), photo(2, "10:00:08", sharpness=9), photo(3, "10:00:16")]
    assert spares(photos, alike(0.97, 3)) == [1, 3]


def test_a_missing_time_needs_more_similarity_and_a_close_place() -> None:
    assert spares([photo(1), photo(2)], alike(0.93)) == []
    assert spares([photo(1), photo(2)], alike(0.98)) == [2]

    far = [photo(1), photo(2, "11:00:00"), photo(3, "12:00:00"), photo(4, "13:00:00"), photo(5)]
    vectors = np.eye(5)
    vectors[4] = vectors[0]
    assert spares(far, vectors) == []


def test_a_tall_and_a_wide_version_are_both_kept() -> None:
    tall = photo(2, "10:00:03").model_copy(update={"width": 400, "height": 600})
    assert spares([photo(1, "10:00:00"), tall], alike(0.99)) == []
