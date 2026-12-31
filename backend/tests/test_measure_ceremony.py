"""The accuracy numbers are only worth something if the measuring is right."""

import numpy as np
import pytest
from measure_ceremony import likely_range, report, train_and_guess
from sklearn.linear_model import LogisticRegression


def test_a_wedding_is_never_in_both_training_and_testing(monkeypatch: pytest.MonkeyPatch) -> None:
    random = np.random.default_rng(0)
    weddings = np.repeat([f"w{n}" for n in range(20)], 5)
    correct = np.repeat(["haldi", "shaadi"] * 10, 5)
    vectors = random.normal(size=(100, 8))
    vectors[:, 0] = np.repeat(np.arange(20), 5)  # carries the wedding, so we can follow it
    trained_on: set[int] = set()
    fit, predict = LogisticRegression.fit, LogisticRegression.predict

    def spy_fit(model: LogisticRegression, x: np.ndarray, y: np.ndarray) -> LogisticRegression:
        trained_on.clear()
        trained_on.update(x[:, 0].astype(int))
        return fit(model, x, y)

    def spy_predict(model: LogisticRegression, x: np.ndarray) -> np.ndarray:
        assert not trained_on & set(x[:, 0].astype(int))
        return predict(model, x)

    monkeypatch.setattr(LogisticRegression, "fit", spy_fit)
    monkeypatch.setattr(LogisticRegression, "predict", spy_predict)
    guesses = train_and_guess(vectors, correct, weddings)
    assert set(guesses) <= {"haldi", "shaadi"}


def test_the_likely_range_is_wider_when_photos_come_from_few_weddings() -> None:
    right = np.tile([True] * 10 + [False] * 10, 5)
    many = np.arange(100)
    few = np.repeat(np.arange(10), 10)
    low, high = likely_range(right, many)
    wide_low, wide_high = likely_range(right, few)
    assert low < 0.5 < high
    assert wide_high - wide_low > high - low


def test_the_report_counts_and_warns(capsys: pytest.CaptureFixture[str]) -> None:
    correct = np.array(["haldi"] * 10 + ["bidaai"] * 2)
    guesses = np.array(["haldi"] * 8 + ["shaadi"] * 2 + ["haldi", "bidaai"])
    report("Test", guesses, correct, np.arange(12))
    shown = capsys.readouterr().out
    assert "9 of 12 correct (75%)" in shown
    assert "found 8 of 10, right when said 8 of 9" in shown
    assert "found 1 of 2, right when said 1 of 1  (too few to judge)" in shown
    assert "2 as shaadi" in shown
