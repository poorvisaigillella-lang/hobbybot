"""Find real posters / covers / artwork for the sample catalog and save them to app/data/catalog_images.json.

Run from the backend folder:   .venv/bin/python -m app.scripts.fetch_catalog_images

Each item is looked up in the matching public API and only accepted when the title matches,
so no unrelated images are used. Items without a confident match keep the generated cover.
The JSON file is used by the seeding step, so the app does not need to repeat these lookups.
"""
import asyncio
import json
from pathlib import Path

import httpx

from app.data.seed_data import catalog_rows
from app.services.content_service import normalize_title
from app.services.external import providers as p
from app.services.external.http import client

OUTPUT = Path(__file__).resolve().parents[1] / "data" / "catalog_images.json"

# Wikipedia articles whose lead image illustrates each hobby
HOBBY_ARTICLES = {  # chosen by checking each photo for relevance and quality
    "Drawing & Painting": ["Painting"], "Photography": ["Photography"], "Travelling": ["Backpacking (travel)"],
    "Cooking & Baking": ["Baking", "Cooking"], "Dancing": ["Dance"], "Sports & Fitness": ["Sport"],
    "Coding & Technology": ["Laptop"], "Reading & Creative Writing": ["Library"], "Playing Guitar": ["Guitar"],
    "Astronomy & Stargazing": ["Amateur astronomy"], "Gardening": ["Vegetable garden"], "Chess": ["Chess"],
    "Filmmaking & Video Editing": ["Filmmaking"], "Hiking & Trekking": ["Hiking"],
    "Yoga & Meditation": ["Surya Namaskar", "Yoga"], "Puzzles & Escape Rooms": ["Escape room"],
    "Learning Languages": ["Dictionary"], "Blogging & Podcasting": ["Podcast"],
    # added hobbies (first article with a good lead image wins)
    "Pottery & Ceramics": ["Pottery", "Ceramic art"], "Knitting & Crochet": ["Knitting", "Crochet"],
    "Calligraphy & Hand Lettering": ["Calligraphy"], "Digital Art & Illustration": ["Graphics tablet", "Digital art"],
    "Origami & Paper Crafts": ["Origami"], "Sewing & Fashion Design": ["Sewing", "Sewing machine"],
    "Graphic Design": ["Graphic design"], "Scrapbooking & Journaling": ["Scrapbooking"],
    "Woodworking & DIY": ["Woodworking"], "Sculpting": ["Sculpture"], "Poetry": ["Poetry", "Poetry reading", "Poet"],
    "Stand-up Comedy": ["Stand-up comedy"], "Singing & Karaoke": ["Karaoke", "Singing"],
    "Playing Piano & Keyboard": ["Piano"], "Drumming": ["Drummer", "Drum kit"], "DJing & Music Production": ["Disc jockey"],
    "Theatre & Acting": ["Theatre"], "Classical Indian Dance": ["Bharatanatyam", "Kathak"],
    "Camping": ["Camping"], "Cycling": ["Cycling"], "Rock Climbing & Bouldering": ["Bouldering", "Rock climbing"],
    "Birdwatching": ["Birdwatching"], "Fishing": ["Recreational fishing", "Fishing"],
    "Scuba Diving & Snorkelling": ["Scuba diving", "Snorkeling"], "Surfing": ["Surfing"], "Road Trips": ["Road trip", "Campervan", "Scenic route"],
    "Skateboarding": ["Skatepark", "Skateboard"], "Cricket": ["Cricket"], "Football": ["Association football"],
    "Badminton": ["Badminton"], "Basketball": ["Basketball"], "Swimming": ["Swimming"],
    "Running & Marathons": ["Marathon", "Running"], "Martial Arts": ["Karate", "Martial arts"],
    "Gym & Weight Training": ["Weight training", "Barbell", "Dumbbell"], "Table Tennis": ["Table tennis", "Table tennis racket"],
    "Robotics & Electronics": ["Robot competition", "Robotics"], "3D Printing": ["3D printing"], "Board Games": ["Board game"],
    "Esports & Game Streaming": ["Esports"], "Speedcubing": ["Speedcubing", "Rubik's Cube"],
    "Game Development": ["Video game development", "Game controller", "Game engine"], "Sudoku & Crosswords": ["Sudoku", "Crossword"],
    "Coffee & Tea Brewing": ["Coffee preparation", "Latte art"], "Interior Decorating": ["Interior design", "Living room", "Interior decoration"],
    "Indoor Plants": ["Houseplant", "Monstera deliciosa", "Potted plant"], "Pet Care & Training": ["Dog training", "Pet"],
    "Street Food Exploring": ["Panipuri", "Street food"], "Comics & Manga": ["Manga cafe", "Manga"],
    "History & Museums": ["Museum"], "Science Experiments": ["Laboratory glassware", "Laboratory"],
    "Public Speaking & Debate": ["Model United Nations", "Public speaking"], "Mindfulness & Journaling": ["Mindfulness", "Diary"],
    "Volunteering": ["Volunteering", "Habitat for Humanity", "Community service"], "Collecting Coins & Stamps": ["Coin collecting", "Philately", "Postage stamp"],
    "Cosplay": ["Cosplay"], "Movie Marathons & Film Clubs": ["Movie theater", "Film club"],
    "Book Clubs": ["Book discussion club", "Bookselling"],
}
# Exact Wikipedia articles, used when a search does not find a confident match
ARTICLE_FALLBACK = {
    "movie|Coco": "Coco (2017 film)", "movie|Parasite": "Parasite (2019 film)", "movie|Get Out": "Get Out",
    "movie|The Notebook": "The Notebook", "movie|The Martian": "The Martian (film)", "movie|Dangal": "Dangal (film)",
    "movie|Gone Girl": "Gone Girl (film)", "movie|La La Land": "La La Land", "movie|3 Idiots": "3 Idiots",
    "movie|Mad Max: Fury Road": "Mad Max: Fury Road", "series|Money Heist": "Money Heist",
    "movie|The Lord of the Rings: The Fellowship of the Ring": "The Lord of the Rings: The Fellowship of the Ring",
    "book|Wings of Fire": "Wings of Fire (autobiography)", "game|Minecraft": "Minecraft",
}


def same(a: str, b: str) -> bool:
    return normalize_title(a) == normalize_title(b)


def close(a: str, b: str) -> bool:
    na, nb = normalize_title(a), normalize_title(b)
    return na == nb or na.startswith(nb) or nb.startswith(na)


EDITION_WORDS = {"complete", "edition", "goty", "game", "of", "the", "year", "definitive", "remastered", "enhanced"}
TVMAZE_NAMES = {"Money Heist": "La Casa de Papel"}


def edition_of(candidate: str, title: str) -> bool:
    """'The Witcher 3: Wild Hunt - Complete Edition' is the same game; 'Minecraft Legends' is not."""
    c, t = normalize_title(candidate), normalize_title(title)
    return c.startswith(t) and set(c[len(t):].split()) <= EDITION_WORDS


async def exists(http: httpx.AsyncClient, url: str) -> bool:
    try:
        r = await http.head(url)
        return r.status_code == 200
    except httpx.HTTPError:
        return False


async def wiki_image(http, article: str) -> str | None:
    return p.wiki_best_image(await p.wikipedia_lookup(http, article), 500)


async def find(http, row: dict) -> dict | None:
    title, category, creator = row["title"], row["category"], row["creator"] or ""
    if category in {"movie", "series"}:
        if category == "series":
            name = TVMAZE_NAMES.get(title, title)
            r = await http.get("https://api.tvmaze.com/singlesearch/shows", params={"q": name})
            if r.status_code == 200 and same(r.json().get("name", ""), name) and (r.json().get("image") or {}).get("medium"):
                return {"image_url": r.json()["image"]["medium"]}
        results = await p.search_wikipedia_watch(http, title, {category}, limit=10)
        match = next((x for x in results if same(x["title"], title) and x["image_url"]
                      and (not x["year"] or not row["year"] or abs(x["year"] - row["year"]) <= 1)), None)
        return {"image_url": match["image_url"]} if match else None
    if category == "book":
        results = await p.search_openlibrary(http, f"{title} {creator}", limit=8)
        match = next((x for x in results if close(x["title"], title) and x["image_url"]), None)
        return {"image_url": match["image_url"]} if match else None
    if category == "music":
        results = await p.search_itunes_music(http, f"{title} {creator.split('&')[0]}", limit=10)
        match = next((x for x in results if close(x["title"], title) and x["image_url"]), None)
        return {"image_url": match["image_url"]} if match else None
    if category == "anime":
        results = await p.search_kitsu(http, title, limit=5)
        match = next((x for x in results if close(x["title"], title) and x["image_url"]), None)
        return {"image_url": match["image_url"]} if match else None
    if category == "game":
        results = await p.search_steam(http, title, limit=8)
        match = next((x for x in results if same(x["title"], title)), None) or \
            next((x for x in results if edition_of(x["title"], title)), None)
        if match:
            portrait, header = match["image_url"], match["extra"]["fallback_image"]
            if await exists(http, portrait):
                return {"image_url": portrait, "fallback_image": header}
            return {"image_url": header}
        image = await wiki_image(http, title)  # games not sold on Steam (Minecraft, Zelda, Valorant)
        return {"image_url": image} if image else None
    if category == "hobby":
        for article in HOBBY_ARTICLES.get(title, [title]):
            image = await wiki_image(http, article)
            if image:
                return {"image_url": image}
        return None
    return None


async def find_with_fallback(http, row: dict) -> dict | None:
    try:
        hit = await find(http, row)
    except httpx.HTTPError:
        hit = None
    article = ARTICLE_FALLBACK.get(f"{row['category']}|{row['title']}")
    if not hit and article:
        image = await wiki_image(http, article)
        hit = {"image_url": image} if image else None
    return hit


async def main() -> None:
    # Resume: keep images found by earlier runs and only look up the rest.
    found = json.loads(OUTPUT.read_text()) if OUTPUT.exists() else {}
    missing = []
    async with client() as http:
        for row in catalog_rows():
            key = f"{row['category']}|{row['title']}"
            if key in found:
                continue
            try:
                hit = await find_with_fallback(http, row)
            except (httpx.HTTPError, ValueError, KeyError) as error:
                hit = None
                print(f"  ! {key}: {error}")
            if hit:
                found[key] = hit
            else:
                missing.append(key)
            print(("✓ " if hit else "✗ ") + key)
            await asyncio.sleep(1.0)  # be polite to free APIs (Wikipedia rate-limits fast clients)
    OUTPUT.write_text(json.dumps(found, indent=2, ensure_ascii=False) + "\n")
    print(f"\nSaved {len(found)} images to {OUTPUT.name}. Missing: {missing or 'none'}")


if __name__ == "__main__":
    asyncio.run(main())
