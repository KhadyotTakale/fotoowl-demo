"""Download the open-licence ceremony test photos listed in docs/ceremony_photos.csv.

Run: uv run --project backend python scripts/download_test_photos.py
"""

from download_demo_photos import ROOT, download

LIST = ROOT / "docs" / "ceremony_photos.csv"
PHOTOS = ROOT / "data" / "eval" / "ceremony"
WIDTH = 960  # OpenCLIP looks at 224 x 224, so small copies are enough

if __name__ == "__main__":
    download(LIST, PHOTOS, WIDTH)
