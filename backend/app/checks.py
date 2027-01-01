"""Request checks: is this ZIP safe to open?"""

import re
import zipfile
from collections.abc import Iterable
from os import SEEK_END
from pathlib import PurePosixPath
from typing import BinaryIO

from app import config


class BadZip(ValueError):
    """The whole upload is refused. The message is shown to the user."""


def is_hidden(name: str) -> bool:
    """Files that Macs add by themselves, not chosen by the user."""
    return any(part == "__MACOSX" or part.startswith(".") for part in PurePosixPath(name).parts)


def explain_no_photos(names: Iterable[str]) -> str:
    if any(name.lower().endswith((".heic", ".heif")) for name in names):
        return "iPhone HEIC photos do not work yet. Save them as JPG and try again."
    return "There are no JPG or PNG photos in it."


def without_relations(text: str, names: Iterable[str]) -> str:
    """Drop sentences that guess how people are related. Only the user can know that."""
    known = " ".join(names).lower()
    guessed = [word for word in config.RELATION_WORDS if not re.search(rf"\b{word}\b", known)]
    if not guessed:
        return text
    pattern = re.compile(rf"\b({'|'.join(guessed)})s?\b", re.IGNORECASE)
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    return " ".join(sentence for sentence in sentences if not pattern.search(sentence))


def check_zip(file: BinaryIO) -> None:
    if file.seek(0, SEEK_END) > config.MAX_ZIP_BYTES:
        raise BadZip("The ZIP is too large.")
    try:
        with zipfile.ZipFile(file) as archive:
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
    names = [item.filename for item in chosen]
    if not any(name.lower().endswith(config.PHOTO_ENDINGS) for name in names):
        raise BadZip(explain_no_photos(names))
    if len(chosen) > config.MAX_PHOTOS:
        raise BadZip(f"The ZIP has more than {config.MAX_PHOTOS} files.")
