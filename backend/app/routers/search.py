"""Autocomplete search (catalog + outside APIs) and adding a picked result to My Interests."""
import re

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.database import get_db
from app.models import ContentItem, User, UserInterest
from app.recommender.features import CATEGORY_GROUP
from app.schemas.profile import InterestOut
from app.schemas.search import SearchGroup, SearchResponse, SearchResult, SelectIn, Showcase
from app.services.content_service import normalize_title
from app.services.external.search import SEARCH_GROUPS, external_search, provider_name, resolve
from app.services.import_service import import_result

router = APIRouter(prefix="/api", tags=["search"])


def _catalog_matches(db: Session, categories: set[str], query: str, limit: int = 5) -> list[ContentItem]:
    """Catalog titles where every typed word starts a word in the title ("av" -> "Avatar")."""
    words = re.findall(r"\w+", query.lower())
    if not words:
        return []
    items = db.scalars(select(ContentItem).where(ContentItem.category.in_(categories))).all()

    def rank(item: ContentItem):
        title_words = re.findall(r"\w+", item.title.lower())
        if not all(any(tw.startswith(w) for tw in title_words) for w in words):
            return None
        return (0 if item.title.lower().startswith(query.lower()) else 1, item.source != "catalog", item.title)

    ranked = sorted((r, i) for i in items if (r := rank(i)) is not None)
    return [i for _, i in ranked[:limit]]


def _from_item(item: ContentItem) -> SearchResult:
    subtitle = ", ".join(item.genres[:3])
    if item.category == "game" and item.extra.get("platforms"):
        subtitle = " · ".join(item.extra["platforms"][:3])
    elif item.category in {"book", "music"} and item.creator:
        subtitle = item.creator
    return SearchResult(
        key=f"catalog:{item.id}", source="catalog", category=item.category, title=item.title, year=item.year,
        creator=item.creator, subtitle=subtitle, genres=item.genres, description=item.description[:220],
        image_url=item.image_url, fallback_image=item.extra.get("fallback_image"), content_id=item.id,
    )


@router.get("/search", response_model=SearchResponse)
async def search(
    category: SearchGroup,
    q: str = Query(min_length=1, max_length=100),
    external: bool = Query(default=True, description="false = catalog matches only (instant)"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = " ".join(q.split())
    categories = SEARCH_GROUPS[category]
    local = [_from_item(i) for i in _catalog_matches(db, categories, query)]
    if category == "hobby" or len(query) < 2 or not external:
        return SearchResponse(results=local, provider="HobbyBot")

    external, ok = await external_search(category, query)
    # Hide outside results that duplicate a catalog title already shown, and link ones already imported.
    shown = {(CATEGORY_GROUP[r.category], normalize_title(r.title)) for r in local}
    imported = {
        (i.source, i.external_id): i.id
        for i in db.scalars(select(ContentItem).where(ContentItem.source.in_({r["source"] for r in external} or {""}),
                                                      ContentItem.external_id.in_([str(r["external_id"]) for r in external] or [""])))
    }
    results = list(local)
    for r in external:
        sig = (CATEGORY_GROUP[r["category"]], normalize_title(r["title"]))
        if sig in shown:
            continue
        shown.add(sig)
        results.append(SearchResult(
            key=r["key"], source=r["source"], category=r["category"], title=r["title"], year=r["year"],
            creator=r["creator"], subtitle=r["subtitle"], genres=r["genres"], description=r["description"][:220],
            image_url=r["image_url"], fallback_image=r["extra"].get("fallback_image"),
            content_id=imported.get((r["source"], str(r["external_id"]))),
        ))
    message = None if ok else "Online search is unavailable right now. Showing HobbyBot catalog matches only."
    return SearchResponse(results=results[:10], external_ok=ok, provider=provider_name(category), message=message)


@router.post("/interests/select", response_model=InterestOut, status_code=status.HTTP_201_CREATED)
async def select_result(data: SelectIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if data.content_id:
        item = db.get(ContentItem, data.content_id)
        if item is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "That title no longer exists.")
    elif data.key.startswith("catalog:"):
        item = db.get(ContentItem, int(data.key.split(":", 1)[1])) if data.key.split(":", 1)[1].isdigit() else None
        if item is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "That title no longer exists.")
    else:
        resolved = await resolve(data.key)
        if resolved is None:
            raise HTTPException(status.HTTP_410_GONE, "This search result has expired. Please search again.")
        item = import_result(db, resolved)
    return add_interest(db, user, item, data.rating)


def add_interest(db: Session, user: User, item: ContentItem, rating: int | None) -> UserInterest:
    """Add a catalog item to the user's interests, refusing duplicates (same item or same title)."""
    group = CATEGORY_GROUP[item.category]
    for entry in db.scalars(select(UserInterest).where(UserInterest.user_id == user.id)):
        same_item = entry.content_id == item.id
        same_title = CATEGORY_GROUP[entry.category] == group and normalize_title(entry.title) == normalize_title(item.title)
        if same_item or same_title:
            raise HTTPException(status.HTTP_409_CONFLICT, f"“{item.title}” is already in your list.")

    entry = UserInterest(user_id=user.id, content_id=item.id, category=item.category, title=item.title,
                         creator=item.creator, genres=list(item.genres), tags=list(item.tags), rating=rating)
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


@router.get("/content-showcase", response_model=Showcase)
def showcase(db: Session = Depends(get_db)):
    """Public: a few real posters per category and hobby images, for category cards (landing + onboarding)."""
    items = db.scalars(select(ContentItem).where(ContentItem.image_url.is_not(None), ContentItem.source == "catalog")
                       .order_by(ContentItem.id)).all()
    categories: dict[str, list[str]] = {}
    hobbies: dict[str, str] = {}
    for item in items:
        if item.category == "hobby":
            hobbies[item.title] = item.image_url
        elif len(categories.setdefault(item.category, [])) < 4 and item.image_url not in categories[item.category]:
            categories[item.category].append(item.image_url)  # skip repeats (two songs from one album)
    categories["hobby"] = list(hobbies.values())[:4]
    return Showcase(categories=categories, hobbies=hobbies)
