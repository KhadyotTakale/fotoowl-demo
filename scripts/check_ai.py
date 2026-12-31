"""Check that every AI model answers.

Run: uv run --project backend python scripts/check_ai.py path/to/photo_with_a_face.jpg
"""

import base64
import sys
from collections.abc import Callable
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

import cv2  # noqa: E402
import groq  # noqa: E402
import numpy as np  # noqa: E402
import open_clip  # noqa: E402
import torch  # noqa: E402
from google import genai  # noqa: E402
from PIL import Image, ImageOps  # noqa: E402

from app import config  # noqa: E402


class Skipped(Exception):
    pass


def find_faces(photo: np.ndarray) -> np.ndarray:
    height, width = photo.shape[:2]
    finder = cv2.FaceDetectorYN.create(
        str(config.YUNET_FILE), "", (width, height), config.FACE_CONFIDENCE
    )
    faces = finder.detect(photo)[1]
    if faces is None:
        raise RuntimeError("no face found in this photo")
    return faces


def check_clip(photo: np.ndarray) -> str:
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    model, _, prepare = open_clip.create_model_and_transforms(
        config.CLIP_MODEL,
        pretrained=config.CLIP_WEIGHTS,
        cache_dir=str(config.MODELS_DIR),
        device=device,
    )
    model.eval()
    image = Image.fromarray(cv2.cvtColor(photo, cv2.COLOR_BGR2RGB))
    with torch.no_grad():
        vector = model.encode_image(prepare(image).unsqueeze(0).to(device))
    return f"{vector.shape[1]} numbers per photo, on {device}"


def check_yunet(photo: np.ndarray) -> str:
    return f"{len(find_faces(photo))} face(s) found"


def check_sface(photo: np.ndarray) -> str:
    reader = cv2.FaceRecognizerSF.create(str(config.SFACE_FILE), "")
    face = reader.alignCrop(photo, find_faces(photo)[0])
    return f"{reader.feature(face).shape[1]} numbers per face"


def ask_groq(model: str, content: str | list[dict]) -> str:
    key = config.settings.groq_api_key.get_secret_value()
    if not key:
        raise Skipped("GROQ_API_KEY is not set in .env")
    answer = groq.Groq(api_key=key, timeout=60).chat.completions.with_raw_response.create(
        model=model, messages=[{"role": "user", "content": content}], max_completion_tokens=500
    )
    text = (answer.parse().choices[0].message.content or "").strip()
    if not text:
        raise RuntimeError("empty answer")
    requests = answer.headers.get("x-ratelimit-limit-requests", "unknown")
    tokens = answer.headers.get("x-ratelimit-limit-tokens", "unknown")
    return f"answered {text[:40]!r}. Limits: requests {requests}, tokens {tokens}"


def check_text(photo: np.ndarray) -> str:
    return ask_groq(config.TEXT_MODEL, "Reply with the word ready.")


def check_vision(photo: np.ndarray) -> str:
    # A plain drawing. Photos are never sent to an online AI.
    buffer = BytesIO()
    Image.new("RGB", (64, 64), "red").save(buffer, "PNG")
    url = "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()
    question = {"type": "text", "text": "What colour is this image? One word."}
    return ask_groq(
        config.VISION_MODEL, [question, {"type": "image_url", "image_url": {"url": url}}]
    )


def check_backup(photo: np.ndarray) -> str:
    key = config.settings.gemini_api_key.get_secret_value()
    if not key:
        raise Skipped("GEMINI_API_KEY is not set in .env")
    client = genai.Client(api_key=key)
    answer = client.models.generate_content(
        model=config.BACKUP_MODEL, contents="Reply with the word ready."
    )
    if not answer.text:
        raise RuntimeError("empty answer")
    return f"answered {answer.text.strip()[:40]!r}"


CHECKS: dict[str, Callable[[np.ndarray], str]] = {
    "OpenCLIP": check_clip,
    "YuNet": check_yunet,
    "SFace": check_sface,
    "GPT-OSS": check_text,
    "Qwen": check_vision,
    "Gemini": check_backup,
}


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    with Image.open(sys.argv[1]) as image:
        upright = ImageOps.exif_transpose(image).convert("RGB")
    upright.thumbnail((config.SMALL_SIZE, config.SMALL_SIZE))
    photo = cv2.cvtColor(np.asarray(upright), cv2.COLOR_RGB2BGR)

    all_passed = True
    for name, check in CHECKS.items():
        try:
            print(f"PASS  {name}: {check(photo)}")
        except Skipped as reason:
            all_passed = False
            print(f"SKIP  {name}: {reason}")
        except Exception as error:  # noqa: BLE001 - one broken model must not hide the others
            all_passed = False
            print(f"FAIL  {name}: {type(error).__name__}: {str(error)[:200]}")
    raise SystemExit(0 if all_passed else 1)


if __name__ == "__main__":
    main()
