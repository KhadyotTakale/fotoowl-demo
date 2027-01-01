"""The only code that reads and writes photo files. They are in S3, or a server like it."""

import re
import shutil
import tempfile
import zipfile
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from io import BytesIO
from pathlib import PurePosixPath
from typing import BinaryIO

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
from PIL import Image

from app import config

SAFE_ID = re.compile(r"[a-z0-9]{1,40}")
SAFE_PICTURE = re.compile(r"[a-z0-9-]{1,60}\.jpg")
TYPES = {".jpg": "image/jpeg", ".png": "image/png"}
MISSING = {"404", "NoSuchKey", "NotFound"}


class Storage:
    """Keeps each album under its own prefix. Originals are written once and never changed."""

    def __init__(self, bucket: str | None = None) -> None:
        settings = config.settings
        self.bucket = bucket or settings.s3_bucket
        self.s3 = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint or None,
            aws_access_key_id=settings.s3_access_key.get_secret_value(),
            aws_secret_access_key=settings.s3_secret_key.get_secret_value(),
            region_name=settings.s3_region,
            config=Config(
                connect_timeout=config.CONNECT_SECONDS,
                read_timeout=60,
                max_pool_connections=40,  # one for each thread of the API
                retries={"total_max_attempts": 3, "mode": "standard"},
            ),
        )

    def check(self) -> None:
        """Raises an error if the photos cannot be reached."""
        self.s3.head_bucket(Bucket=self.bucket)

    def make_bucket(self) -> None:
        try:
            self.check()
        except ClientError as error:
            if error.response["Error"]["Code"] not in MISSING:
                raise
            self.s3.create_bucket(Bucket=self.bucket)

    def delete_bucket(self) -> None:
        """Only for tests and checks, which use a bucket of their own."""
        for page in self.s3.get_paginator("list_objects_v2").paginate(Bucket=self.bucket):
            for item in page.get("Contents", []):
                self.s3.delete_object(Bucket=self.bucket, Key=item["Key"])
        self.s3.delete_bucket(Bucket=self.bucket)

    @staticmethod
    def _key(album_id: str, *parts: str) -> str:
        if not SAFE_ID.fullmatch(album_id):
            raise ValueError("Bad album ID")
        return "/".join(("albums", album_id, *parts))

    def _save(self, key: str, data: bytes, content_type: str = TYPES[".jpg"]) -> None:
        self.s3.put_object(Bucket=self.bucket, Key=key, Body=data, ContentType=content_type)

    def _read(self, key: str) -> tuple[bytes, str]:
        try:
            found = self.s3.get_object(Bucket=self.bucket, Key=key)
        except ClientError as error:
            if error.response["Error"]["Code"] in MISSING:
                raise FileNotFoundError(key) from error
            raise
        return found["Body"].read(), found["ContentType"]

    def save_upload(self, album_id: str, file: BinaryIO) -> None:
        file.seek(0)
        # upload_fileobj closes its file, but the web framework still needs the one it gave us.
        with tempfile.TemporaryFile() as copy:
            shutil.copyfileobj(file, copy)
            copy.seek(0)
            self.s3.upload_fileobj(copy, self.bucket, self._key(album_id, "upload.zip"))

    @contextmanager
    def open_upload(self, album_id: str) -> Iterator[BinaryIO]:
        """The uploaded ZIP as a temporary file, because reading a ZIP jumps back and forth."""
        with tempfile.TemporaryFile() as file:
            self.s3.download_fileobj(self.bucket, self._key(album_id, "upload.zip"), file)
            file.seek(0)
            yield file

    def save_original(self, album_id: str, photo_id: int, suffix: str, data: bytes) -> None:
        if suffix not in TYPES:
            raise ValueError("Only JPG and PNG photos can be saved")
        key = self._key(album_id, "originals", str(photo_id))
        try:
            # "*" means: only if there is nothing with this name yet. S3 checks it, not we.
            self.s3.put_object(
                Bucket=self.bucket, Key=key, Body=data, ContentType=TYPES[suffix], IfNoneMatch="*"
            )
        except ClientError as error:
            if error.response["Error"]["Code"] != "PreconditionFailed":
                raise
            if self._read(key)[0] != data:
                raise FileExistsError(key) from error

    def original_file(self, album_id: str, photo_id: int) -> tuple[bytes, str]:
        """The photo exactly as it was uploaded, and its type."""
        return self._read(self._key(album_id, "originals", str(photo_id)))

    def read_original(self, album_id: str, photo_id: int) -> Image.Image:
        return as_image(self.original_file(album_id, photo_id)[0])

    def save_small(self, album_id: str, photo_id: int, image: Image.Image) -> None:
        buffer = BytesIO()
        image.convert("RGB").save(buffer, "JPEG", quality=config.SMALL_QUALITY)
        self._save(self._key(album_id, "small", f"{photo_id}.jpg"), buffer.getvalue())

    def small_file(self, album_id: str, photo_id: int) -> bytes:
        return self._read(self._key(album_id, "small", f"{photo_id}.jpg"))[0]

    def read_small(self, album_id: str, photo_id: int) -> Image.Image:
        return as_image(self.small_file(album_id, photo_id))

    def save_picture(self, album_id: str, name: str, data: bytes) -> None:
        self._save(self._picture_key(album_id, name), data)

    def picture_file(self, album_id: str, name: str) -> bytes:
        return self._read(self._picture_key(album_id, name))[0]

    def _picture_key(self, album_id: str, name: str) -> str:
        if not SAFE_PICTURE.fullmatch(name):
            raise ValueError("Bad picture name")
        return self._key(album_id, "reviews", name)

    def save_print(self, album_id: str, name: str, pages: Iterable[tuple[str, bytes]]) -> None:
        """Save the print pages as one ZIP. JPGs are already small, so they are only stored."""
        with tempfile.TemporaryFile() as file:
            with zipfile.ZipFile(file, "w", zipfile.ZIP_STORED) as archive:
                for file_name, data in pages:
                    archive.writestr(file_name, data)
            file.seek(0)
            self.s3.upload_fileobj(file, self.bucket, self._print_key(album_id, name))

    def has_print(self, album_id: str, name: str) -> bool:
        try:
            self.s3.head_object(Bucket=self.bucket, Key=self._print_key(album_id, name))
        except ClientError as error:
            if error.response["Error"]["Code"] in MISSING:
                return False
            raise
        return True

    def stream_print(self, album_id: str, name: str) -> Iterator[bytes]:
        """In parts, because the file is too large to hold in memory for every user."""
        found = self.s3.get_object(Bucket=self.bucket, Key=self._print_key(album_id, name))
        return found["Body"].iter_chunks(1024 * 1024)

    def _print_key(self, album_id: str, name: str) -> str:
        return self._key(album_id, "prints", f"{name}.zip")


def zip_photos(target: BinaryIO, photos: Iterable[tuple[str, BinaryIO]]) -> None:
    """Photos chosen one by one become the same kind of ZIP, so there is one way in."""
    with zipfile.ZipFile(target, "w", zipfile.ZIP_STORED) as archive:
        for number, (name, file) in enumerate(photos, start=1):
            safe = PurePosixPath(name.replace("\\", "/")).name.lstrip(".") or "photo"
            if safe in archive.NameToInfo:
                safe = f"{number}-{safe}"
            with archive.open(safe, "w", force_zip64=True) as entry:
                shutil.copyfileobj(file, entry)


def as_image(data: bytes) -> Image.Image:
    with Image.open(BytesIO(data)) as image:
        image.load()
        return image
