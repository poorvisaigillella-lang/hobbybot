"""Fill or refresh the Library by hand (the server also does this automatically in the background).

    cd backend
    .venv/bin/python -m app.scripts.harvest_library            # finish / run the full harvest, all kinds
    .venv/bin/python -m app.scripts.harvest_library series     # one kind: movie, series or book
    .venv/bin/python -m app.scripts.harvest_library --refresh  # only fetch the newest releases
"""
import asyncio
import logging
import sys

from app.db.database import SessionLocal
from app.db.init_db import init_db
from app.models.library import LIBRARY_KINDS
from app.services.library.harvest import harvest, status


async def main(kinds: list[str], refresh: bool) -> None:
    init_db()
    await asyncio.gather(*(harvest(kind, refresh=refresh) for kind in kinds))
    with SessionLocal() as db:
        for kind, info in status(db).items():
            print(f"{kind:7} {info['count']:>7} titles  ({info['status']}: {info['message']})")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    args = sys.argv[1:]
    chosen = [a for a in args if a in LIBRARY_KINDS] or list(LIBRARY_KINDS)
    asyncio.run(main(chosen, "--refresh" in args))
