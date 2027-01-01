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
    screen_url: str = "http://127.0.0.1:3000"  # where a worker takes pictures of the pages
    # These match compose.yaml, which is only for this computer. A server sets its own.
    database_url: SecretStr = SecretStr("postgresql+psycopg://album:album@127.0.0.1:5433/album")
    redis_url: SecretStr = SecretStr("redis://127.0.0.1:6380/0")
    metrics_port: int = 0  # where a worker shows its metrics. 0 means nowhere
    metrics_host: str = "127.0.0.1"
    s3_endpoint: str = "http://127.0.0.1:8333"  # empty means Amazon itself
    s3_region: str = "us-east-1"
    s3_bucket: str = "wedding-albums"
    s3_access_key: SecretStr = SecretStr("album")
    s3_secret_key: SecretStr = SecretStr("album-secret")


settings = Settings()

DATABASE_CONNECTIONS = 10  # kept open for each program. It may open as many again when busy
CONNECT_SECONDS = 5
JOB_LOST_SECONDS = 6 * 3600  # a job that is not finished by then is given to another worker

# Models on the Mac
CLIP_MODEL = "ViT-B-32"
CLIP_WEIGHTS = "laion2b_s34b_b79k"
YUNET_FILE = MODELS_DIR / "face_detection_yunet_2023mar.onnx"
SFACE_FILE = MODELS_DIR / "face_recognition_sface_2021dec.onnx"

# Models online
TEXT_MODEL = "openai/gpt-oss-120b"
VISION_MODEL = "qwen/qwen3.8-27b"
BACKUP_MODEL = "gemini-3.5-flash-lite"

# The sample wedding on the first screen. It is shown only if this file is in the data folder.
SAMPLE_FILE = "demo.zip"
SAMPLE_CREDIT = {
    "author": "Goutam1962",
    "author_link": "https://commons.wikimedia.org/wiki/User:Goutam1962",
    "licence": "CC BY-SA 4.0",
    "licence_link": "https://creativecommons.org/licenses/by-sa/4.0",
}

# Clean photos
SAVE_AT_ONCE = 8  # files sent to the storage at the same time
SMALL_SIZE = 1024
SMALL_QUALITY = 90
MAX_ZIP_BYTES = 500 * 1024 * 1024
MAX_UNPACKED_BYTES = 2 * 1024 * 1024 * 1024
MAX_PHOTOS = 500
RECENT_ALBUMS = 6  # on the first screen
PHOTO_ENDINGS = (".jpg", ".jpeg", ".png")
MAX_PIXELS = 100_000_000

# Embeddings
EMBED_BATCH = 16

# Ceremony. Chosen on the 41 demo photos with scripts/compare_demo.py.
UNSURE_MARGIN = 0.3
NEIGHBOUR_MINUTES = 10
CLIP_SCALE = 100.0

# Repeats. Chosen on the 41 demo photos with scripts/compare_demo.py.
REPEAT_SIMILARITY = 0.89
REPEAT_SECONDS = 10
REPEAT_SIMILARITY_NO_TIME = 0.95
REPEAT_PLACES_NO_TIME = 3

# Faces
FACE_CONFIDENCE = 0.8
MIN_FACE_SHARE = 0.03  # of the photo's shorter side
FACE_PICTURE = 160

# People. Chosen by eye on the 41 demo photos. At 0.6, different people join into one group.
MIN_FACE_PIXELS = 45  # on the small copy. Smaller faces are not compared
FACE_DISTANCE = 0.45
MAX_NAME_LENGTH = 30

CEREMONY_DESCRIPTIONS: dict[str, list[str]] = {
    "haldi": [
        "a haldi ceremony with yellow turmeric paste on the bride's face",
        "women putting turmeric paste on the bride or groom before an Indian wedding",
        "a bride in a yellow saree with flower jewellery at her haldi",
        "women in yellow and orange sarees around the bride at a haldi",
        "a bowl of yellow turmeric paste with marigold flowers",
    ],
    "mehndi": [
        "a close-up of henna being drawn on the bride's hands",
        "a bride showing the dark mehndi designs on her palms",
        "women having henna put on their hands at a mehndi party",
        "henna cones and mehndi decorations",
    ],
    "shaadi": [
        "an Indian bride and groom sitting under a wedding mandap",
        "a Hindu wedding couple at the sacred fire with a priest",
        "a bride and groom wearing flower garlands at their wedding",
        "a portrait of an Indian bride in a red saree with gold jewellery",
        "a groom in a sherwani or dhoti at his wedding",
        "the groom putting sindoor on the bride",
    ],
    "reception": [
        "an Indian wedding couple standing on a decorated reception stage",
        "guests greeting the newly married couple at a wedding reception",
        "a wedding reception party with evening lights and dinner",
        "a couple in evening clothes cutting a wedding cake",
    ],
    "bidaai": [
        "a family crying and hugging as the bride leaves home",
        "an emotional farewell after an Indian wedding",
        "throwing rice backwards while leaving the house",
        "a car decorated with flowers taking the couple away",
    ],
    "other": [
        "a photo of a building, food or a landscape",
        "a portrait of a person with a plain background",
        "people standing together in everyday clothes",
    ],
}

# Page pictures
PICTURE_WIDTH = 1800
PICTURE_QUALITY = 85
PICTURE_TIMEOUT_MS = 20_000

# Print: 36 x 12 inches at 300 dots an inch is 10,800 x 3,600
PRINT_WIDTH = 3600
PRINT_SCALE = 3
PRINT_DPI = 300
PRINT_QUALITY = 95
PRINT_TIMEOUT_MS = 60_000
SOFT_BELOW_DPI = 150  # a photo with fewer dots an inch may look soft

# AI client
AI_TIMEOUT_SECONDS = 60
AI_RETRIES = 2
# Groq holds back this many tokens of the 8,000 a minute while it answers, so more room means more
# waiting. Measured: a story plan needs about 2,100 tokens, a page review about 250.
AI_MAX_TOKENS = {TEXT_MODEL: 4000, VISION_MODEL: 1000}

# Story
ALBUM_PAGES = 8
MAX_PAGES = 12
MAX_PHOTOS_ON_PAGE = 4
MAX_TITLE_LENGTH = 40

STORY_PROMPT = f"""You plan a premium wedding album in the style of a magazine.
You get a list of photos as text. Decide which photos go together and in what order.

Rules:
- Make about {ALBUM_PAGES} pages, and never more than {MAX_PAGES}.
- Each page has 1 to {MAX_PHOTOS_ON_PAGE} photos from one ceremony.
- The first photo of a page is the big one. Prefer a sharp photo with 1 to 3 faces.
- Use a photo at most once. You do not have to use every photo.
- Keep all pages of one ceremony together, in the order the ceremonies are listed.
- Inside a ceremony, follow the time.
- Change the number of photos from page to page. Give a strong photo a page of its own.
- Give each page a short title of at most {MAX_TITLE_LENGTH} characters, in plain warm English.
  Never invent names, places or relations. You may use a name that is in the list.
  You cannot see the photos, so a title is about the ceremony or the time of day. Never say what a
  photo shows: no smiles, feelings or actions of a person, no "portrait", and no number of people.
  Good titles: "Golden morning", "The blessings begin", "As evening falls".
- If photos name the people in them, give the big places to the named people.

Answer only with JSON in this shape:
{{"pages": [{{"ceremony": "haldi", "title": "Golden morning", "photos": [3, 1, 4]}}]}}"""

# The planner never sees the photos, so a title with one of these words would be a guess.
# "First night" has a private meaning at an Indian wedding.
TITLE_WORDS_REFUSED = (
    "portrait", "smile", "smiling", "laugh", "tears", "glance", "gaze", "kiss", "solo", "duo",
    "trio", "couple", "group", "first night",
)  # fmt: skip

STORY_AGAIN = """Your last plan was refused for these reasons:
{problems}
Send the whole corrected plan as JSON."""

# Layout, in inches. One album page is a full spread with the fold in the middle.
SPREAD_WIDTH = 36.0
SPREAD_HEIGHT = 12.0
FOLD_MARGIN = 0.4
FACE_PADDING = 0.15  # room kept around a face, as a share of the face
MIN_KEPT = 0.82  # a framed photo is cropped only if this much of it stays
IDEAL_EMPTY = 0.45

# An AI must never guess how real people are related. A word is allowed once the user used it.
RELATION_WORDS = (
    "mother", "mom", "mum", "father", "dad", "parent", "sister", "brother", "sibling", "aunt",
    "uncle", "cousin", "grandmother", "grandfather", "grandparent", "daughter", "son", "wife",
    "husband", "friend", "bridesmaid",
)  # fmt: skip
NO_REASON = "The art director looked at this page."

# Art director
GOOD_SCORE = 8
MAX_LOOKS = 3
# How alike two photos on one page may be. Chosen by eye on the demo photos.
ALMOST_THE_SAME = 0.88
QUITE_ALIKE = 0.84

REVIEW_PROMPT = """You are the art director of a premium wedding album in the style of a magazine.
You see one finished album page. It is a wide spread, and the fold is in the middle.
The picture may reach you more than once: whole, and cut into pieces. It is always the same single
page. Trust the list for how many photos there are, where they are and which ones look alike.
The designer chose the sizes, the positions and the empty space on purpose, and code already checked
them. So judge the photos and how they work together, not the empty space. A page must never look
crowded.

Give 0, 1 or 2 points for each question. 2 is excellent, 1 is acceptable, 0 is weak. Be strict.
- strong_main_photo: is the big photo sharp, emotional and worth its size?
- balance_and_space: do the sizes fit together, with no photo that is too tiny to enjoy?
- matching_light: do the photos match in light and colour?
- people_visible: are the important people clearly visible? If the list names people, they are
  the important ones.

Then choose the one fix that would help most, using only the photo numbers in the list. If photos
look alike, remove or swap the weaker one. You cannot see the photos that are not used yet.
{"action": "remove_photo", "page": 1, "photo_id": 3}
{"action": "swap_photo", "page": 1, "photo_id": 3, "new_photo_id": 9}
{"action": "set_hero", "page": 1, "photo_id": 3}
{"action": "make_bigger", "page": 1, "photo_id": 3}
{"action": "simplify_page", "page": 1}
{"action": "no_action", "reason": "why no fix is needed"}

Answer only with JSON in this shape:
{"strong_main_photo": 1, "balance_and_space": 1, "matching_light": 2, "people_visible": 2,
"reason": "one or two short sentences", "fix": {...}}
The reason is shown to the couple. Say kindly and clearly what works and what the fix improves, and
call photos by what they show. You do not know who people are or how they are related, so never
say mother, sister or friend: say "a woman" or "a guest". Never mention empty or white space, and
never mention code."""

# Typed changes
# With this wording, "sacred fire" finds the fire photos. Without it, it did not.
SEARCH_WORDING = "a wedding photo of {}"
SEARCH_WINDOW = 0.012  # how much worse than the best match a photo may be
MIN_SEARCH_SIMILARITY = 0.22  # on the demo photos, "a dog" and "a car" stay below this

CHAT_PROMPT = """You turn a message about a wedding album into exactly one action.
The message can be in any language, often English, Hindi or Marathi, or a mix.
If no page is named, use the page the user is looking at.
Write "search" in English, as a short description of what the photo should show.
Leave "search" empty if the message does not say what the photo should show. Never fill it with
general words such as "new photo", or with only a person or a ceremony.
If the user describes a photo in words, put the words in "search". Code finds the photo, so never
ask the user for its number.
Ceremonies: haldi, mehndi, shaadi, reception, bidaai, other. Set "ceremony" only if it is named.

Allowed actions:
{"action": "add_photos", "page": 1, "search": "sacred fire", "people": ["Bride"],
 "ceremony": "shaadi", "count": 1}
{"action": "remove_photo", "page": 1, "photo_id": 3}
{"action": "swap_photo", "page": 1, "photo_id": 3, "search": "smiling", "people": ["Bride"]}
{"action": "set_hero", "page": 1, "search": "women laughing", "people": []}
{"action": "set_hero", "page": 1, "photo_id": 3}
{"action": "make_bigger", "page": 1, "photo_id": 3}
{"action": "simplify_page", "page": 1}
{"action": "no_action", "reason": "why this is not possible, in one friendly sentence"}

- "Too crowded" or "too many photos" means simplify_page.
- Use no_action if the message is not about changing the album, or if no action fits.
- "people" may hold only names from the list "People the user named", spelled the same way.
  Match them by meaning in any language: "aai" is Mother if Mother is in the list.
- If the message needs a person who is not in that list, use no_action and say that the person
  must first be named on the People page.

Answer only with the JSON of one action."""
