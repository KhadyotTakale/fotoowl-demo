"""Download the open-licence demo photos listed in docs/demo_credits.csv. Safe to run again.

Run: uv run --project backend python scripts/download_demo_photos.py
"""

import csv
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from itertools import batched
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API = "https://commons.wikimedia.org/w/api.php"
HEADERS = {"User-Agent": "wedding-album-demo/0.1"}
WIDE = 3840  # large enough for print, and a size Wikimedia keeps ready


def fetch(url: str) -> bytes:
    for attempt in range(6):
        try:
            request = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            if error.code not in (429, 503) or attempt == 5:
                raise
            time.sleep(5 * (attempt + 1))
    raise RuntimeError("not reached")


def find_links(titles: list[str], width: int) -> dict[str, str]:
    question = {
        "action": "query",
        "titles": "|".join(f"File:{title}" for title in titles),
        "prop": "imageinfo",
        "iiprop": "url",
        "iiurlwidth": width,
        "format": "json",
    }
    answer = json.loads(fetch(f"{API}?{urllib.parse.urlencode(question)}"))
    return {
        page["title"].removeprefix("File:"): page["imageinfo"][0]["thumburl"]
        for page in answer["query"]["pages"].values()
    }


def download(credits: Path, target: Path, width: int) -> None:
    """Download every photo in the list that is not there yet."""
    target.mkdir(parents=True, exist_ok=True)
    with credits.open(encoding="utf-8", newline="") as file:
        rows = [row for row in csv.DictReader(file) if not (target / row["file"]).exists()]
    for some in batched(rows, 50):  # Wikimedia answers at most 50 titles at once
        links = find_links([row["title"] for row in some], width)
        for row in some:
            temporary = target / f"{row['file']}.part"
            temporary.write_bytes(fetch(links[row["title"]]))
            temporary.rename(target / row["file"])
            print(f"downloaded  {row['file']}", flush=True)
            time.sleep(1)
    print(f"All photos are in {target.relative_to(ROOT)}")


def main() -> None:
    download(ROOT / "docs" / "demo_credits.csv", ROOT / "data" / "demo", WIDE)


if __name__ == "__main__":
    main()
