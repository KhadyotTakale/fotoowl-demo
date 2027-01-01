"""Compare the app's answers on the demo photos with docs/demo_photos.csv.

These photos are used to choose the settings, so the result is not the app's accuracy.
Needs the S3 server: docker compose up -d --wait
Run: uv run --project backend python scripts/compare_demo.py
"""

import csv
import sys
import tempfile
import uuid
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.models import Photo  # noqa: E402
from app.steps.ceremony import decide_ceremonies, score_ceremonies  # noqa: E402
from app.steps.clean import clean_photos  # noqa: E402
from app.steps.embed import load_clip  # noqa: E402
from app.steps.repeats import find_repeats  # noqa: E402
from app.storage import Storage  # noqa: E402

Pairs = set[tuple[int, int]]


def pairs(groups: list[int | None]) -> Pairs:
    """Every two photos that are in the same group."""
    return {
        (i + 1, j + 1)
        for i in range(len(groups))
        for j in range(i + 1, len(groups))
        if groups[i] is not None and groups[i] == groups[j]
    }


def show_ceremonies(photos: list[Photo], correct: list[str], name: str) -> None:
    wrong = [(p, right) for p, right in zip(photos, correct, strict=True) if p.ceremony != right]
    print(f"\nCeremony, {name}: {len(photos) - len(wrong)} of {len(photos)} correct")
    for photo, right in wrong:
        top = sorted(photo.ceremony_scores.items(), key=lambda item: -item[1])[:2]
        scores = ", ".join(f"{ceremony} {score:.2f}" for ceremony, score in top)
        print(f"  photo {photo.id}: {photo.ceremony}, should be {right} ({scores})")


def main() -> None:
    with (ROOT / "docs" / "demo_photos.csv").open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    storage = Storage(f"check-{uuid.uuid4().hex[:12]}")
    storage.make_bucket()
    try:
        with tempfile.TemporaryFile() as file:
            with zipfile.ZipFile(file, "w") as archive:
                for row in rows:
                    archive.write(ROOT / "data" / "demo_timed" / row["file"], row["file"])
            storage.save_upload("demo", file)
        photos, _ = clean_photos("demo", storage)
        clip = load_clip()
        vectors = clip.images(storage.read_small("demo", photo.id) for photo in photos)
    finally:
        storage.delete_bucket()

    scores = score_ceremonies(vectors, clip)
    for photo, found in zip(photos, scores, strict=True):
        photo.ceremony_scores = found
    correct = [row["ceremony"] for row in rows]
    if "--all" in sys.argv:
        for photo in photos:
            top = sorted(photo.ceremony_scores.items(), key=lambda item: -item[1])[:2]
            print(photo.id, ", ".join(f"{name} {score:.2f}" for name, score in top))
    show_ceremonies(decide_ceremonies(photos, use_time=False), correct, "photo only")
    show_ceremonies(decide_ceremonies(photos), correct, "with the time rule")

    numbers = {row["file"]: number for number, row in enumerate(rows)}
    expected = pairs([numbers[row["repeat_of"] or row["file"]] for row in rows])
    found = pairs([photo.repeat_group for photo in find_repeats(photos, vectors)])
    likeness = vectors @ vectors.T
    print(f"\nRepeats: {len(expected & found)} of {len(expected)} pairs found")
    for title, wrong in (("missed", expected - found), ("wrongly joined", found - expected)):
        for first, second in sorted(wrong):
            score = likeness[first - 1, second - 1]
            print(f"  {title}: photos {first} and {second}, similarity {score:.3f}")


if __name__ == "__main__":
    main()
