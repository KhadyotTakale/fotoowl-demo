"""Bring the database up to date and make the bucket. Run it after every update:

python -m app.prepare
"""

from alembic import command
from alembic.config import Config

from app import config
from app.storage import Storage


def update_tables(url: str | None = None) -> None:
    alembic = Config(config.ROOT / "backend" / "alembic.ini")
    alembic.attributes["url"] = url
    command.upgrade(alembic, "head")


if __name__ == "__main__":
    update_tables()
    Storage().make_bucket()
    print("The database and the photo storage are ready.")
