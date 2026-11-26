"""Creates all tables and applies small schema upgrades. Called once when the API starts.

create_all only creates tables that do not exist yet; it never deletes data. Columns added in later
versions are added to existing databases by `upgrade_schema`, so nobody has to delete hobbybot.db.
"""
from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

import app.models  # noqa: F401  (registers every model on Base.metadata)
from app.db.database import Base, engine as default_engine

# (table, column, SQL type and default) added after version 1.0
NEW_COLUMNS = [
    ("content_items", "source", "VARCHAR(20) NOT NULL DEFAULT 'catalog'"),
    ("content_items", "external_id", "VARCHAR(200)"),
]


def upgrade_schema(engine: Engine) -> list[str]:
    applied = []
    inspector = inspect(engine)
    with engine.begin() as conn:
        for table, column, ddl in NEW_COLUMNS:
            existing = {c["name"] for c in inspector.get_columns(table)}
            if column not in existing:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))
                applied.append(f"{table}.{column}")
        conn.execute(text(
            "CREATE UNIQUE INDEX IF NOT EXISTS ix_content_source_external ON content_items (source, external_id)"
        ))
        # Data fix: full-size TVMaze posters (up to 1 MB each) -> the medium size used everywhere else
        conn.execute(text(
            "UPDATE content_items SET image_url = REPLACE(image_url, '/original_untouched/', '/medium_portrait/') "
            "WHERE image_url LIKE 'https://static.tvmaze.com/%/original_untouched/%'"
        ))
    return applied


def init_db(engine: Engine = default_engine) -> None:
    Base.metadata.create_all(bind=engine)
    upgrade_schema(engine)
