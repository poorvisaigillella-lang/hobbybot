"""HobbyBot FastAPI entry point: creates tables, loads the sample catalog and registers all routers."""
import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.db.database import SessionLocal
from app.db.init_db import init_db
from app.db.seed import seed_content
from app.routers import activity, auth, chat, content, images, library, profile, recommendations, search, system
from app.services.library.harvest import scheduled_harvest

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()  # create any missing tables
    with SessionLocal() as db:
        seed_content(db)  # load / refresh the sample catalog
    warm_up = asyncio.create_task(images.warm_catalog_images())  # cache posters in the background
    # Fill / refresh the movie, series and book Library from free APIs in the background
    library_sync = asyncio.create_task(scheduled_harvest()) if settings.library_auto_harvest else None
    yield
    warm_up.cancel()
    if library_sync:
        library_sync.cancel()


app = FastAPI(title=settings.app_name, version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for module in (system, auth, profile, search, content, activity, recommendations, chat, images, library):
    app.include_router(module.router)


# ---------------------------------------------------------------- website (production)
# After `npm run build`, the React app in frontend/dist is served by this same server, so the whole site runs
# as one service on one address. In development Vite serves the site instead and this block does nothing.
_dist = settings.frontend_dist_path
if (_dist / "index.html").exists():
    app.mount("/assets", StaticFiles(directory=_dist / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def website(path: str):
        if path.startswith("api/") or path == "api":
            raise HTTPException(status_code=404, detail="Not found")
        file = (_dist / path).resolve()
        if path and file.is_file() and file.is_relative_to(_dist.resolve()):
            return FileResponse(file)  # favicon, robots.txt, ...
        return FileResponse(_dist / "index.html")  # React Router handles /dashboard, /library, ...
