"""Takes a picture of an album page, exactly as it looks on the screen."""

from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager

from playwright.sync_api import Route, sync_playwright

from app import config
from app.models import Album, AlbumPage

TakePicture = Callable[[AlbumPage], bytes]
OpenCamera = Callable[[str, bool], AbstractContextManager[TakePicture]]

# The page is ready when every photo and the fonts are loaded.
READY = """() => {
  const page = document.querySelector('[data-page]');
  if (!page || document.fonts.status !== 'loaded') return false;
  return [...page.querySelectorAll('img')].every((img) => img.complete && img.naturalWidth > 0);
}"""


@contextmanager
def open_camera(album_id: str, for_print: bool = False) -> Iterator[TakePicture]:
    """Opens one hidden browser and takes as many page pictures as needed.

    For print, the page uses the original photos and has three times the dots.
    """
    width = config.PRINT_WIDTH if for_print else config.PICTURE_WIDTH
    scale = config.PRINT_SCALE if for_print else 1
    quality = 100 if for_print else config.PICTURE_QUALITY
    timeout = config.PRINT_TIMEOUT_MS if for_print else config.PICTURE_TIMEOUT_MS
    photos = "?photos=original" if for_print else ""
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            tab = browser.new_page(
                viewport={"width": width, "height": width // 3}, device_scale_factor=scale
            )
            tab.set_default_timeout(timeout)

            def take(page: AlbumPage) -> bytes:
                # Give the screen this version of the page, which may not be saved yet.
                album = Album(album_id=album_id, planned_by="rules", pages=[page])

                def answer(route: Route) -> None:
                    route.fulfill(json=album.model_dump(mode="json"))

                address = f"**/api/albums/{album_id}"
                tab.unroute(address)
                tab.route(address, answer)
                tab.goto(f"{config.settings.screen_url}/print/{album_id}/{page.page}{photos}")
                tab.wait_for_function(READY)
                return tab.locator("[data-page]").screenshot(type="jpeg", quality=quality)

            yield take
        finally:
            browser.close()
