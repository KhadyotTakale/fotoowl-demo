"""Takes a picture of an album page, exactly as it looks on the screen."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager

from playwright.sync_api import sync_playwright

from app import config

TakePicture = Callable[[int], bytes]

# The page is ready when every photo and the fonts are loaded.
READY = """() => {
  const page = document.querySelector('[data-page]');
  if (!page || document.fonts.status !== 'loaded') return false;
  return [...page.querySelectorAll('img')].every((img) => img.complete && img.naturalWidth > 0);
}"""


@contextmanager
def camera(album_id: str) -> Iterator[TakePicture]:
    """Opens one hidden browser and takes as many page pictures as needed."""
    size = {"width": config.PICTURE_WIDTH, "height": config.PICTURE_WIDTH // 3}
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            tab = browser.new_page(viewport=size)
            tab.set_default_timeout(config.PICTURE_TIMEOUT_MS)

            def take(number: int) -> bytes:
                tab.goto(f"{config.SCREEN_URL}/print/{album_id}/{number}")
                tab.wait_for_function(READY)
                return tab.locator("[data-page]").screenshot(
                    type="jpeg", quality=config.PICTURE_QUALITY
                )

            yield take
        finally:
            browser.close()
