"""Request checks: is this ZIP safe to open?"""

import zipfile
from pathlib import Path, PurePosixPath

from app import config


class BadZip(ValueError):
    """The whole upload is refused. The message is shown to the user."""


def is_hidden(name: str) -> bool:
    """Files that Macs add by themselves, not chosen by the user."""
    return any(part == "__MACOSX" or part.startswith(".") for part in PurePosixPath(name).parts)


def check_zip(path: Path) -> None:
    if path.stat().st_size > config.MAX_ZIP_BYTES:
        raise BadZip("The ZIP is too large.")
    try:
        with zipfile.ZipFile(path) as archive:
            files = [item for item in archive.infolist() if not item.is_dir()]
    except (zipfile.BadZipFile, OSError) as error:
        raise BadZip("This is not a valid ZIP file.") from error

    for item in files:
        name = item.filename.replace("\\", "/")
        if name.startswith("/") or ".." in name.split("/") or ":" in name.split("/")[0]:
            raise BadZip("The ZIP has a file path that leaves the album folder.")
    if sum(item.file_size for item in files) > config.MAX_UNPACKED_BYTES:
        raise BadZip("The ZIP is too large once unpacked.")

    chosen = [item for item in files if not is_hidden(item.filename)]
    if not chosen:
        raise BadZip("The ZIP is empty.")
    if len(chosen) > config.MAX_PHOTOS:
        raise BadZip(f"The ZIP has more than {config.MAX_PHOTOS} files.")
