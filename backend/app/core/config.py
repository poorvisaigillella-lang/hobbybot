"""Application configuration loaded from environment variables / backend/.env."""
from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Absolute path of the backend/ folder, so the app works no matter where it is started from.
BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    app_name: str = "HobbyBot API"
    environment: str = "development"

    database_url: str = "sqlite:///./hobbybot.db"

    jwt_secret_key: str = "change-me-to-a-long-random-string"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 1440

    # Optional: free TMDB key (https://www.themoviedb.org/settings/api) for richer movie/series search.
    # Without it, HobbyBot uses Wikipedia + TVMaze, which need no key.
    tmdb_api_key: str = ""

    # Library (movies / series / books from 2000 onward). The harvester fills the local library from free
    # APIs in the background; set LIBRARY_AUTO_HARVEST=false to only harvest with the manual script.
    library_auto_harvest: bool = True
    library_first_year: int = 2000
    # Days between automatic refreshes that pick up new releases
    library_refresh_days: int = 3

    # Deployment: where downloaded posters are cached (default backend/image_cache) and where the built
    # React app is (default frontend/dist). When the built app exists, this server also serves the website.
    image_cache_dir: str = ""
    frontend_dist: str = ""

    # Comma-separated list in .env, exposed as a list via cors_origin_list
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    @field_validator("database_url")
    @classmethod
    def resolve_relative_sqlite_path(cls, value: str) -> str:
        """Turn 'sqlite:///./hobbybot.db' into an absolute path inside backend/.

        Without this, starting uvicorn from a different folder would silently
        create a second, empty database file there.
        """
        prefix = "sqlite:///./"
        if value.startswith(prefix):
            return f"sqlite:///{BACKEND_DIR / value[len(prefix):]}"
        return value

    @property
    def image_cache_path(self) -> Path:
        return Path(self.image_cache_dir) if self.image_cache_dir else BACKEND_DIR / "image_cache"

    @property
    def frontend_dist_path(self) -> Path:
        return Path(self.frontend_dist) if self.frontend_dist else BACKEND_DIR.parent / "frontend" / "dist"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
