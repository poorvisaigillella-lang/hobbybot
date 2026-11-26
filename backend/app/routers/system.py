"""System endpoints: health check and database status."""
from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.database import Base, get_db

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health")
def health_check() -> dict:
    """Used by the frontend (and you) to confirm the backend is running."""
    settings = get_settings()
    return {"status": "ok", "app": settings.app_name, "environment": settings.environment}


@router.get("/system/db-status")
def database_status(db: Session = Depends(get_db)) -> dict:
    """Lists every table and how many rows it has. Handy for checking the database during the demo."""
    tables = {
        table.name: db.execute(select(func.count()).select_from(table)).scalar_one()
        for table in Base.metadata.sorted_tables
    }
    return {"status": "ok", "table_count": len(tables), "tables": tables}
