"""Library: browse, search, filter and sort movies, series and books released from 2000 onward."""
import math
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, get_optional_user
from app.db.database import get_db
from app.models import User
from app.models.library import LibraryItem
from app.routers.search import add_interest
from app.schemas.profile import InterestOut
from app.schemas.content import ContentOut, ItemStatus
from app.services.library import content_link, harvest, query

router = APIRouter(prefix="/api/library", tags=["library"])

KIND_PATTERN = "^(movie|series|book)$"


class LibraryItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: str
    title: str
    year: int | None
    release_date: str | None
    genres: list[str]
    language: str | None
    country: str | None
    rating: float | None
    rating_scale: int
    vote_count: int | None
    platform: str | None
    author: str | None
    description: str
    image_url: str | None
    source: str
    extra: dict
    # Catalog id once someone has liked / rated / added this title, and the current user's status for it
    content_id: int | None = None
    status: ItemStatus = ItemStatus()


def _with_status(db: Session, user: User | None, rows: list[LibraryItem]) -> list[LibraryItemOut]:
    info = content_link.statuses(db, user.id if user else None, rows)
    return [LibraryItemOut.model_validate(r).model_copy(update={"content_id": info[r.id][0], "status": info[r.id][1]})
            for r in rows]


class LibraryPage(BaseModel):
    items: list[LibraryItemOut]
    total: int
    page: int
    page_size: int
    pages: int
    online_searched: bool = False
    online_ok: bool = True
    sync: dict


class AddIn(BaseModel):
    rating: int | None = Field(default=None, ge=1, le=5)


@router.get("/status")
def library_status(db: Session = Depends(get_db)):
    return harvest.status(db)


@router.get("/{kind}/facets")
def library_facets(kind: str = Path(pattern=KIND_PATTERN), db: Session = Depends(get_db)):
    return query.facets(db, kind)


@router.get("/item/{item_id}", response_model=LibraryItemOut)
async def library_item(item_id: int, user: User | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    item = db.get(LibraryItem, item_id)
    if item is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "That title is not in the library.")
    return _with_status(db, user, [await harvest.complete_details(db, item)])[0]


@router.post("/item/{item_id}/content", response_model=ContentOut)
async def link_to_catalog(item_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Give a library title a catalog id, so it can be liked, rated, favourited or marked watched / read."""
    item = db.get(LibraryItem, item_id)
    if item is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "That title is not in the library.")
    content = content_link.materialize(db, await harvest.complete_details(db, item))
    out = content_link.library_as_content(db, user.id, [item])[0]
    return out.model_copy(update={"id": content.id})


@router.post("/item/{item_id}/add", response_model=InterestOut, status_code=status.HTTP_201_CREATED)
async def add_to_interests(item_id: int, data: AddIn, user: User = Depends(get_current_user),
                           db: Session = Depends(get_db)):
    """Copy a library title into the recommender's catalog and add it to the user's interests."""
    item = db.get(LibraryItem, item_id)
    if item is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "That title is not in the library.")
    content = content_link.materialize(db, await harvest.complete_details(db, item))
    return add_interest(db, user, content, data.rating)


@router.get("/{kind}", response_model=LibraryPage)
async def browse(
    kind: str = Path(pattern=KIND_PATTERN),
    q: str = Query("", max_length=100),
    year_from: int | None = Query(None, ge=1900, le=2100),
    year_to: int | None = Query(None, ge=1900, le=2100),
    genre: list[str] = Query(default_factory=list),
    language: str | None = Query(None, max_length=40),
    min_rating: float | None = Query(None, ge=0, le=10),
    platform: str | None = Query(None, max_length=80),
    author: str | None = Query(None, max_length=100),
    sort: str = Query("popular"),
    page: int = Query(1, ge=1, le=10000),
    page_size: int = Query(24, ge=1, le=60),
    online: bool = True,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    if sort not in query.SORTS_BY_KIND[kind]:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"Unknown sort for {kind}: {sort}")
    if year_from and year_to and year_from > year_to:
        year_from, year_to = year_to, year_from
    filters = query.LibraryFilters(
        kind=kind, q=" ".join(q.split()), year_from=year_from, year_to=year_to,
        genres=[g for g in genre if g][:5], language=language or None, min_rating=min_rating,
        platform=platform or None, author=(author or "").strip() or None, sort=sort,
    )
    # A search also asks the outside API (first page only), so titles not harvested yet are found and
    # added to the library. Results are cached for 30 minutes, so typing does not repeat API calls.
    online_searched, online_ok = False, True
    search_text = filters.q or (filters.author if kind == "book" else "") or ""
    if online and page == 1 and len(search_text) >= 2:
        online_searched = True
        online_ok = await harvest.online_search(db, kind, search_text)
    items, total = query.search(db, filters, page, page_size)
    return LibraryPage(
        items=_with_status(db, user, items), total=total, page=page, page_size=page_size, pages=max(1, math.ceil(total / page_size)),
        online_searched=online_searched, online_ok=online_ok, sync={**harvest.status(db)[kind], "today": date.today().isoformat()},
    )
