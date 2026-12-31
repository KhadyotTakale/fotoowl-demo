"""Download the open-licence demo photos listed in docs/demo_credits.csv. Safe to run again.

Run: uv run --project backend python scripts/download_demo_photos.py
"""

import csv
import json
import time
import urllib.error
import urllib.parse
import urllib.request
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


def find_links(titles: list[str]) -> dict[str, str]:
    question = {
        "action": "query",
        "titles": "|".join(f"File:{title}" for title in titles),
        "prop": "imageinfo",
        "iiprop": "url",
        "iiurlwidth": WIDE,
        "format": "json",
    }
    answer = json.loads(fetch(f"{API}?{urllib.parse.urlencode(question)}"))
    return {
        page["title"].removeprefix("File:"): page["imageinfo"][0]["thumburl"]
        for page in answer["query"]["pages"].values()
    }


def main() -> None:
    target = ROOT / "data" / "demo"
    target.mkdir(parents=True, exist_ok=True)
    with (ROOT / "docs" / "demo_credits.csv").open(encoding="utf-8", newline="") as file:
        rows = [row for row in csv.DictReader(file) if not (target / row["file"]).exists()]
    if rows:
        links = find_links([row["title"] for row in rows])
        for row in rows:
            temporary = target / f"{row['file']}.part"
            temporary.write_bytes(fetch(links[row["title"]]))
            temporary.rename(target / row["file"])
            print(f"downloaded  {row['file']}", flush=True)
            time.sleep(1)
    print("All demo photos are in data/demo")


if __name__ == "__main__":
    main()
