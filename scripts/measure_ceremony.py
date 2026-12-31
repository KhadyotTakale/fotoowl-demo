"""Measure ceremony detection on real photos that were not used to choose any setting.

Compares two ways on the same photos: the app's descriptions, and a small model trained on
OpenCLIP numbers. Photos of one wedding are never in both training and testing.
Run: uv run --project backend python scripts/measure_ceremony.py
"""

import csv
import sys
from collections import Counter

import numpy as np
from download_test_photos import LIST, PHOTOS, ROOT
from PIL import Image, ImageOps
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedGroupKFold

sys.path.insert(0, str(ROOT / "backend"))

from app import config  # noqa: E402
from app.steps.ceremony import score_ceremonies  # noqa: E402
from app.steps.embed import load_clip  # noqa: E402

PARTS = 5
TOO_FEW = 10
ROUNDS = 2000


def read_photo(name: str) -> Image.Image:
    with Image.open(PHOTOS / name) as image:
        return ImageOps.exif_transpose(image).convert("RGB")


def train_and_guess(vectors: np.ndarray, correct: np.ndarray, weddings: np.ndarray) -> np.ndarray:
    """Every photo is guessed by a model that never saw its wedding."""
    guesses = np.empty_like(correct)
    parts = StratifiedGroupKFold(n_splits=PARTS, shuffle=True, random_state=0)
    for train, test in parts.split(vectors, correct, weddings):
        model = LogisticRegression(alpha=0.1, max_iter=2000, class_weight="balanced")
        guesses[test] = model.fit(vectors[train], correct[train]).predict(vectors[test])
    return guesses


def likely_range(right: np.ndarray, weddings: np.ndarray) -> tuple[float, float]:
    """Where the score would fall 95 times out of 100 with other weddings like these."""
    random = np.random.default_rng(0)
    groups = [right[weddings == name] for name in np.unique(weddings)]
    scores = [
        np.concatenate([groups[i] for i in random.integers(len(groups), size=len(groups))]).mean()
        for _ in range(ROUNDS)
    ]
    low, high = np.percentile(scores, [2.5, 97.5])
    return float(low), float(high)


def report(title: str, guesses: np.ndarray, correct: np.ndarray, weddings: np.ndarray) -> None:
    right = guesses == correct
    low, high = likely_range(right, weddings)
    print(f"\n{title}: {right.sum()} of {len(right)} correct ({right.mean():.0%})")
    print(f"  With other weddings, probably between {low:.0%} and {high:.0%}")
    for name in sorted(set(correct)):
        real, said = correct == name, guesses == name
        both = (real & said).sum()
        precision = f"{both} of {said.sum()}" if said.any() else "never said"
        note = "  (too few to judge)" if real.sum() < TOO_FEW else ""
        mistakes = Counter(guesses[real & ~said].tolist()).most_common(2)
        wrong = ", ".join(f"{count} as {other}" for other, count in mistakes)
        print(f"  {name:10} found {both} of {real.sum()}, right when said {precision}{note}")
        if wrong:
            print(f"             mistaken: {wrong}")


def main() -> None:
    with LIST.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    correct = np.array([row["ceremony"] for row in rows])
    weddings = np.array([row["wedding_id"] for row in rows])
    print(f"{len(rows)} photos from {len(set(weddings))} weddings. Not the demo photos.")

    clip = load_clip()
    vectors = clip.images(read_photo(row["file"]) for row in rows)
    scores = score_ceremonies(vectors, clip)
    guesses = np.array([max(found, key=found.__getitem__).value for found in scores])
    report("Descriptions, as in the app", guesses, correct, weddings)

    top = np.sort([list(found.values()) for found in scores], axis=1)
    sure = top[:, -1] - top[:, -2] >= config.UNSURE_MARGIN
    print(
        f"\n  The app is sure about {sure.sum()} of {len(rows)} photos, "
        f"and {(guesses == correct)[sure].sum()} of those are correct"
    )

    trained = train_and_guess(vectors, correct, weddings)
    report("Small trained model", trained, correct, weddings)


if __name__ == "__main__":
    main()
