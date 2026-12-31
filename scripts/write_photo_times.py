"""Put the times from docs/demo_photos.csv into copies of the demo photos.

Reads data/demo/, writes data/demo_timed/ and never changes the photos it reads.
Run: uv run --project backend python scripts/write_photo_times.py
"""

import csv
from datetime import datetime
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
EXIF_IFD = 0x8769
DATE_TIME = 0x0132
DATE_TIME_ORIGINAL = 0x9003
DATE_TIME_DIGITIZED = 0x9004


def write_time(source: Path, target: Path, taken_at: datetime | None) -> None:
    """Copy one JPG with a new time. No time removes any time already in the photo."""
    with Image.open(source) as image:
        if image.format != "JPEG":
            raise ValueError(f"{source.name} is not a JPG")
        exif = image.getexif()
        details = exif.get_ifd(EXIF_IFD)
        for tag in (DATE_TIME_ORIGINAL, DATE_TIME_DIGITIZED):
            details.pop(tag, None)
        exif.pop(DATE_TIME, None)
        if taken_at:
            details[DATE_TIME_ORIGINAL] = taken_at.strftime("%Y:%m:%d %H:%M:%S")
        target.parent.mkdir(parents=True, exist_ok=True)
        image.save(target, "JPEG", quality="keep", exif=exif)


def main() -> None:
    source, target = ROOT / "data" / "demo", ROOT / "data" / "demo_timed"
    with (ROOT / "docs" / "demo_photos.csv").open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))

    missing = [row["file"] for row in rows if not (source / row["file"]).is_file()]
    if missing:
        raise SystemExit(f"These photos are not in data/demo: {', '.join(missing)}")

    for row in rows:
        text = (row["taken_at"] or "").strip()
        taken_at = datetime.fromisoformat(text) if text else None
        write_time(source / row["file"], target / row["file"], taken_at)
    print(f"Wrote {len(rows)} photos to {target.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
