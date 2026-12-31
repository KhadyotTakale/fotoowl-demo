"""All settings in one place: keys, model names, thresholds and descriptions."""

from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]
MODELS_DIR = ROOT / "models"


class Settings(BaseSettings):
    """Values that differ between computers. Read from .env or the environment."""

    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    groq_api_key: SecretStr = SecretStr("")
    gemini_api_key: SecretStr = SecretStr("")
    data_dir: Path = ROOT / "data"


settings = Settings()

# Models on the Mac
CLIP_MODEL = "ViT-B-32"
CLIP_WEIGHTS = "laion2b_s34b_b79k"
YUNET_FILE = MODELS_DIR / "face_detection_yunet_2023mar.onnx"
SFACE_FILE = MODELS_DIR / "face_recognition_sface_2021dec.onnx"

# Models online
TEXT_MODEL = "openai/gpt-oss-120b"
VISION_MODEL = "qwen/qwen3.8-27b"
BACKUP_MODEL = "gemini-3.8-flash"

# Clean photos
SMALL_SIZE = 1024
SMALL_QUALITY = 90
MAX_ZIP_BYTES = 500 * 1024 * 1024
MAX_UNPACKED_BYTES = 2 * 1024 * 1024 * 1024
MAX_PHOTOS = 500
MAX_PIXELS = 100_000_000

# Embeddings
EMBED_BATCH = 16

# Ceremony. First guesses, to be tuned on labelled photos.
UNSURE_MARGIN = 0.15
NEIGHBOUR_MINUTES = 10
CLIP_SCALE = 100.0

# Repeats. First guesses, to be tuned on labelled photos.
REPEAT_SIMILARITY = 0.95
REPEAT_SECONDS = 10
REPEAT_SIMILARITY_NO_TIME = 0.97
REPEAT_PLACES_NO_TIME = 3

# Faces
FACE_CONFIDENCE = 0.8
MIN_FACE_SHARE = 0.03  # of the photo's shorter side

CEREMONY_DESCRIPTIONS: dict[str, list[str]] = {
    "haldi": [
        "a haldi ceremony with yellow turmeric paste on the bride's face",
        "people putting turmeric paste on the bride or groom before an Indian wedding",
        "a bride in yellow clothes with marigold flowers at her haldi",
        "a bowl of yellow turmeric paste with marigold flowers",
    ],
    "mehndi": [
        "henna being drawn on the bride's hands",
        "a bride showing the mehndi on her palms",
        "a mehndi ceremony with women and henna designs",
        "henna cones and mehndi decorations",
    ],
    "shaadi": [
        "an Indian bride and groom sitting under a wedding mandap",
        "a Hindu wedding couple walking around the sacred fire",
        "a bride and groom exchanging flower garlands",
        "a bride in a red wedding saree or lehenga with gold jewellery",
        "a groom in a sherwani and turban at his wedding",
    ],
    "reception": [
        "an Indian wedding couple standing on a decorated reception stage",
        "guests greeting the newly married couple at a wedding reception",
        "a wedding reception party with evening lights and dinner",
        "a couple in evening clothes cutting a wedding cake",
    ],
    "bidaai": [
        "a bride crying and hugging her parents as she leaves home",
        "an emotional bidaai farewell after an Indian wedding",
        "a bride throwing rice over her shoulder as she leaves",
        "a newly married couple leaving in a car decorated with flowers",
    ],
    "other": [
        "a photo of a building, food or a landscape",
        "a portrait of a person with a plain background",
        "people standing together in everyday clothes",
    ],
}
