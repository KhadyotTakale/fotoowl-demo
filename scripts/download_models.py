"""Download the AI models that run on the Mac. Safe to run again.

Run: uv run --project backend python scripts/download_models.py
"""

import hashlib
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app import config  # noqa: E402

ZOO = (
    "https://media.githubusercontent.com/media/opencv/opencv_zoo/"
    "48b10fa505aeb51fbd127fc60a5c660040e823b7/models"
)
FILES = {
    config.YUNET_FILE: (
        f"{ZOO}/face_detection_yunet/{config.YUNET_FILE.name}",
        "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4",
    ),
    config.SFACE_FILE: (
        f"{ZOO}/face_recognition_sface/{config.SFACE_FILE.name}",
        "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79",
    ),
}


def download(path: Path, url: str, expected: str) -> None:
    if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == expected:
        print(f"ready       {path.name}")
        return
    with urllib.request.urlopen(url, timeout=60) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != expected:
        raise SystemExit(f"{path.name} is not the file we expected. Nothing was saved.")
    path.write_bytes(data)
    print(f"downloaded  {path.name}")


def main() -> None:
    config.MODELS_DIR.mkdir(exist_ok=True)
    for path, (url, expected) in FILES.items():
        download(path, url, expected)

    import open_clip

    open_clip.create_model(
        config.CLIP_MODEL, pretrained=config.CLIP_WEIGHTS, cache_dir=str(config.MODELS_DIR)
    )
    print(f"ready       OpenCLIP {config.CLIP_MODEL}")


if __name__ == "__main__":
    main()
