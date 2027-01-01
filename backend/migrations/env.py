"""Alembic runs this. It brings the tables of a real database up to date."""

from alembic import context
from sqlalchemy import create_engine

from app import config
from app.tables import metadata

url = context.config.attributes.get("url") or config.settings.database_url.get_secret_value()
engine = create_engine(url)
with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=metadata)
    with context.begin_transaction():
        context.run_migrations()
engine.dispose()
