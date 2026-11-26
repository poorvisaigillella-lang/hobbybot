# HobbyBot – Personalized Hobby & Entertainment Recommender

BTech AI & DS mini project. HobbyBot recommends movies, web series, books, music, anime, games and
hobbies based on what each user likes, using a content-based recommendation engine
(TF-IDF + cosine similarity + weighted genre matching + feedback).

## How to start it (the easy way)

1. Open the `hobby bot` folder in Finder.
2. Double-click **`Start HobbyBot.command`**.
   - The first time, macOS may ask for permission. If it says it "cannot be opened", right-click the file → **Open** → **Open**.
   - The first start installs packages and takes a minute or two. Later starts take a few seconds.
3. Your browser opens **http://127.0.0.1:5173** automatically.
4. To stop HobbyBot, close the Terminal window (or press Ctrl+C in it).

You need Python 3 and Node.js installed (both are already installed on this Mac).

## Try it (demo walkthrough)

Test accounts created while testing (you can also make your own):

| Email | Password | What it has |
|---|---|---|
| `demo@example.com` | `demo1234` | Interstellar, Photography, a favourite |
| `riya@example.com` | `test1234` | Made with the new onboarding: Stranger Things, Dark, Wednesday, a Harry Potter book, Coldplay's *Yellow*, Photography, Travelling, Hindi |

1. **Sign up** with any name, email and a password (8+ characters with a letter and a number).
2. **Profile setup**:
   - **Step 1:** pick the categories you enjoy from picture cards.
   - **Steps 2+:** one step per category you picked. Type in the search box (e.g. "Av" or
     "Stranger Things") and suggestions with posters appear as you type. Tap to add, rate with stars, ✕ to remove.
   - **Hobbies:** select from photo cards or type your own.
   - **Last step:** preferred languages and favourite categories, then **Save profile**.
3. **Dashboard** shows your interests and personalised picks for every category, plus cross-category picks
   and "Discover Something New". Each card says *why* it was recommended.
4. **Give feedback** on any card: 👍 like, 👎 dislike, ❤️ favourite, ✓ watched/read, or ★ rating. Click
   *Refresh recommendations* to see the list change.
5. **Explore**: search everything, filter by category and genre, and click a card for details and similar items.
6. **Library**: tens of thousands of movies, web series and books from 2000 to today. Pick a tab, then combine
   filters (year range, genre, language, rating, platform or author) and a sort order. Click a card for
   details and **Add to my interests**. Example: Movies → 2016–2020 → Thriller → Korean → 7+ → Rating: highest first.
7. **HobbyBot Chat**: try "Recommend a movie similar to Interstellar", "Suggest some mystery books",
   "What should I watch this weekend?", "Suggest a new hobby based on my interests", "I'm bored".
8. **Log out and log back in**: everything is still there.

## Pages

| Page | What it does |
|---|---|
| Landing | Introduction and features |
| Register / Login | Account creation and login (passwords are bcrypt-hashed) |
| Profile Setup | Step-by-step interest collection after signing up |
| Dashboard | Welcome, stats, your interests, recommendations in every category, cross-category, discover |
| My Interests | View, add, edit and delete everything you told HobbyBot |
| Explore | Search, browse by category, filter by genre, item details |
| Library | Large movie / web series / book library (2000–today) with filters, sorting, infinite scroll and details |
| Recommendations | Tabs per category + Cross-Category + Discover, with score breakdown |
| HobbyBot Chat | Rule-based chatbot that uses your saved preferences |
| Favorites | Saved items, liked items, and watched/read/played history |
| Settings | Update name/email, change password, reset feedback, log out, delete account |

## Project structure

```
hobby bot/
├── Start HobbyBot.command       Double-click to run everything
├── backend/                     FastAPI server (Python)
│   ├── app/
│   │   ├── main.py              App entry: creates tables, loads sample data, registers routes
│   │   ├── core/                Settings (.env), password hashing + JWT, auth dependency
│   │   ├── db/                  Database connection, table creation, sample-data seeding
│   │   ├── models/              Database tables (SQLAlchemy)
│   │   ├── schemas/             Input validation and API response shapes (Pydantic)
│   │   ├── routers/             API endpoints: auth, profile/interests, content, feedback/favorites,
│   │   │                        recommendations, chat, system
│   │   ├── services/            Shared helpers (title matching, item status)
│   │   ├── recommender/         The recommendation engine (see docs/recommendation-algorithm.md)
│   │   ├── chatbot/             Rule-based HobbyBot chatbot
│   │   └── data/seed_data.py    Sample catalog: 159 items across 7 categories
│   ├── tests/                   Automated tests (pytest)
│   └── hobbybot.db              SQLite database (created automatically)
├── frontend/                    React + Tailwind website (Vite)
│   └── src/
│       ├── api/                 All calls to the backend
│       ├── components/          Cards, item popup, star rating, layout, interest editor…
│       ├── context/             Login state and notifications
│       ├── hooks/               Feedback actions
│       ├── pages/               One file per page
│       └── utils/               Category icons/colours, interest-section config
└── docs/
    ├── database.md              Tables and ER diagram
    └── recommendation-algorithm.md   How recommendations are calculated
```

## Online search & images (no API keys needed)

| Category | Search source | Images |
|---|---|---|
| Movies & web series | Wikipedia (+ TVMaze for series genres/posters); TMDB if you add a key | Official posters |
| Books | Open Library | Book covers |
| Music | iTunes Search | Album artwork |
| Anime | Kitsu | Anime posters |
| Games | Steam store | Game covers + platforms |
| Hobbies | HobbyBot catalog | Photos from Wikipedia / Wikimedia Commons |

- **Catalog first:** HobbyBot's own catalog matches appear instantly. Online results follow a moment later.
- **Importing:** a title picked from online search is added to the shared catalog, so the recommender can use it.
- **If the internet is down:** search still shows catalog matches, with a message.
- **Image cache:** every image is downloaded once into `backend/image_cache/` and served locally. This avoids
  hosts throttling the browser and keeps the demo working offline.
- **Optional TMDB key:** for TMDB movie/TV search, put a free key in `backend/.env` as `TMDB_API_KEY=...`.
  Get it at https://www.themoviedb.org/settings/api. Without a key, Wikipedia + TVMaze are used.
- **Refreshing catalog images:** `cd backend && .venv/bin/python -m app.scripts.fetch_catalog_images`.
  Results are saved in `app/data/catalog_images.json`.

## The Library (movies, web series and books from 2000 to today)

The Library is a separate, much larger collection than the recommender's catalog. It is downloaded from free
APIs into the `library_items` table **automatically in the background** when the server starts. The first
download takes about an hour for movies (the page shows progress); series and books take a few minutes.
Every few days the server fetches new releases again, so the library keeps growing.

| Tab | Where the data comes from (no keys needed) | Size after the first download |
|---|---|---|
| Movies | Cinemeta (yearly and genre lists, IMDb ratings, posters) + Wikipedia's "<year> Hindi/Tamil/Telugu/Malayalam/Kannada/Bengali/Marathi-language films" and Korean/Japanese/Chinese film lists. Language of Indian films: Wikipedia category, or Wikidata | 20,000+ and growing |
| Web Series | TVMaze full show index: language, genres, rating, original network / streaming platform | ~72,000 |
| Books | Open Library, 25 subjects (fiction, self-help, finance, young adult, Indian writing…) | ~10,000 |

- **Filters** (all combine with AND): year presets or a custom range, genres (titles must have every selected
  genre), language, minimum rating, plus network/platform for series and author for books. Filter options
  and their counts come from the data itself.
- **Sorting:** popularity, year, name A–Z / Z–A, rating (and author for books). Titles with no year or no rating
  always go last, in both directions; they are never counted as 0. Movie ratings from films almost nobody has
  rated come after well-known films in rating sorts.
- **Search** looks in the library *and* online (Cinemeta / TVMaze / Open Library, or TMDB with a key). New
  matches are added to the library, so search is not limited to what has been downloaded.
- **Paging:** 24 titles per page, loaded automatically as you scroll (infinite scroll) with a *Load more* button.
- **Run the download by hand** (optional):

  ```bash
  cd backend && .venv/bin/python -m app.scripts.harvest_library
  ```

  Use `--refresh` to fetch only new releases, or name one tab: `movie`, `series` or `book`. Stop the server
  first, so the two downloads don't run at the same time.
- **With a TMDB key** (`TMDB_API_KEY` in `backend/.env`), movies come from TMDB instead: exact original language
  for every film, vote counts, and lists per language for Hindi, Tamil, Telugu, Malayalam, Kannada, Korean,
  Japanese, Chinese, Spanish and French.

## Sample data

| Category | Items |
|---|---|
| Movies + Web Series | 16 + 9 = 25 |
| Books | 17 |
| Music | 17 |
| Anime | 12 |
| Games | 12 |
| Hobbies | 76, in 8 groups: Creative & Arts, Music & Performing, Outdoor & Adventure, Sports & Fitness, Games & Tech, Food & Home, Learning & Mind, Social & Collecting |

158 of the 159 catalog items have real posters/covers/photos. Minecraft has no free cover
image on Wikipedia or Steam, so it shows a generated cover instead of an unrelated picture.
Titles users add through search join the catalog with their own posters.

## Deploying it online

HobbyBot runs as **one service**: the `Dockerfile` builds the React site and the FastAPI server serves both
the site and the API on the same address. The SQLite database and poster cache live in `/data`, which must be
a persistent disk, otherwise accounts are lost on every restart.

**Render (recommended):**
1. Push this folder to a GitHub repository.
2. On render.com: **New → Blueprint**, pick the repository. `render.yaml` sets up a **free** web service with
   the health check and a random `JWT_SECRET_KEY`. On the free plan the site sleeps after 15 idle minutes and
   its data is wiped on every restart; to keep accounts, switch to the Starter plan with a disk at `/data`
   (see the comment in `render.yaml`).
3. Optionally add `TMDB_API_KEY` in the service's *Environment* tab.
4. When the deploy is green, open the `.onrender.com` address. The first start creates an empty database:
   register a new account. The Library fills itself in the background (series and books in minutes, movies in
   about an hour).

Any other Docker host works the same way: build the `Dockerfile`, mount a persistent volume at `/data`, set
`JWT_SECRET_KEY` to a long random string, and keep one instance (SQLite is a single file).

## Running parts manually (for developers)

```bash
cd "backend" && .venv/bin/uvicorn app.main:app --reload --port 8000
```

```bash
cd "frontend" && npm run dev
```

- API docs (interactive): http://127.0.0.1:8000/docs
- Database status: http://127.0.0.1:8000/api/system/db-status

Run the backend tests:

```bash
cd "backend" && .venv/bin/python -m pytest -q
```

If a page ever shows up blank after updating packages, delete `frontend/node_modules/.vite` and start again.
