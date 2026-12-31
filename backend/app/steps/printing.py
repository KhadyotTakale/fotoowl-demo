"""Step 9. Print files: exact size, 300 dots an inch, and a list of photos that may look soft."""

from io import BytesIO

from PIL import Image, ImageOps

from app import config
from app.models import Album, SoftPhoto
from app.storage import Storage


def for_print(picture: bytes) -> bytes:
    """The same picture, marked as 300 dots an inch so a printer knows its real size."""
    buffer = BytesIO()
    dpi = (config.PRINT_DPI, config.PRINT_DPI)
    with Image.open(BytesIO(picture)) as image:
        image.save(buffer, "JPEG", quality=config.PRINT_QUALITY, subsampling=0, dpi=dpi)
    return buffer.getvalue()


def find_soft_photos(album: Album, storage: Storage) -> list[SoftPhoto]:
    soft = []
    for page in album.pages:
        for item in page.placements:
            photo = ImageOps.exif_transpose(storage.read_original(album.album_id, item.photo_id))
            dots = round(photo.width * item.crop.w / item.box.w)
            if dots < config.SOFT_BELOW_DPI:
                soft.append(SoftPhoto(page=page.page, photo_id=item.photo_id, dots_per_inch=dots))
    return soft
