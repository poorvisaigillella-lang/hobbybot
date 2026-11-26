# HobbyBot Database Design

SQLite database file: `backend/hobbybot.db` (created automatically on first start).
ORM: SQLAlchemy 2. Models live in `backend/app/models/`.

## ER diagram

```mermaid
erDiagram
    USERS ||--|| USER_PROFILES : has
    USERS ||--o{ USER_INTERESTS : adds
    USERS ||--o{ FEEDBACK : gives
    USERS ||--o{ FAVORITES : saves
    USERS ||--o{ RECOMMENDATION_HISTORY : receives
    CONTENT_ITEMS |o--o{ USER_INTERESTS : "may match"
    CONTENT_ITEMS ||--o{ FEEDBACK : "is rated in"
    CONTENT_ITEMS ||--o{ FAVORITES : "is saved in"
    CONTENT_ITEMS ||--o{ RECOMMENDATION_HISTORY : "is recommended in"

    USERS {
        int id PK
        string name
        string email UK
        string password_hash
        datetime created_at
    }
    USER_PROFILES {
        int id PK
        int user_id FK,UK
        text bio
        json favorite_genres
        json favorite_creators
        json preferences
        bool onboarding_complete
    }
    USER_INTERESTS {
        int id PK
        int user_id FK
        int content_id FK "nullable"
        string category
        string title
        string creator
        json genres
        json tags
        int rating "1-5"
    }
    CONTENT_ITEMS {
        int id PK
        string title
        string category "movie|series|book|music|anime|game|hobby"
        text description
        json genres
        json tags
        string creator
        int year
        string image_url
        json extra
        string source "catalog|wiki|tmdb|kitsu|openlibrary|itunes|steam"
        string external_id "id in that API"
    }
    FEEDBACK {
        int id PK
        int user_id FK
        int content_id FK
        string reaction "like|dislike"
        int rating "1-5"
        bool consumed
    }
    FAVORITES {
        int id PK
        int user_id FK
        int content_id FK
        datetime created_at
    }
    RECOMMENDATION_HISTORY {
        int id PK
        int user_id FK
        int content_id FK
        float score
        string reason
        string source
        datetime created_at
    }
```

## Tables

| Table | Purpose |
|---|---|
| `users` | Account: name, unique email, bcrypt password hash |
| `user_profiles` | One per user: favourite genres and creators per category, other preferences |
| `user_interests` | Titles the user already watched / read / listened to / played, and their hobbies, with ratings |
| `content_items` | The catalog. Movies, series, books, music, anime, games and hobbies share one table, told apart by `category` |
| `feedback` | Like / dislike, star rating and "already consumed" flag. One row per user and item |
| `favorites` | Items the user saved |
| `recommendation_history` | What was recommended, with its score and reason |

## Changes in version 1.1

- `content_items.source` and `content_items.external_id` were added, with a unique index on the pair. Titles a
  user picks from online search are stored once, with their poster and the id of the API they came from.
- Existing databases are upgraded automatically at startup (`app/db/init_db.py → upgrade_schema`): missing
  columns are added with `ALTER TABLE`. No data is lost and nothing needs to be deleted.
- New profile preferences are stored in the existing `user_profiles.preferences` JSON: `favorite_categories`,
  `languages`, `music_mood`, `gaming_style`, `gaming_platform` and `anime_characters`.

## Changes in version 1.2 – the Library

Two new tables. Existing tables are unchanged, and both new tables are created automatically at startup.

| Table | Purpose |
|---|---|
| `library_items` | Movies, web series and books from 2000 onward, downloaded from Cinemeta, Wikipedia, TVMaze, Open Library (or TMDB). Columns: `kind`, `source`, `external_id`, `dedupe_key`, `title`, `sort_title`, `year`, `release_date`, `genres` (+ `genres_text` for fast filtering), `language`, `country`, `rating`, `rating_scale` (10 or 5), `vote_count`, `popularity`, `platform`, `author`, `description`, `image_url`, `extra` |
| `library_sync` | Download progress per kind (status, resume cursor, last full download, last refresh) |

- Unique indexes on `(kind, source, external_id)` and `(kind, dedupe_key)`, where `dedupe_key` = normalised title +
  year. The same title is never stored twice, even when two APIs return it.
- Indexes on `(kind, year)`, `(kind, rating)`, `(kind, sort_title)`, `(kind, popularity)` and `(kind, language)` keep
  filtering and sorting fast across tens of thousands of rows.
- `rating` is NULL when a source has no rating (or too few votes). NULL is sorted last and never counts as 0.
- The library is kept apart from `content_items`, so recommendations stay fast. **Add to my interests** copies a
  library title into `content_items` and creates a `user_interests` row, so the recommender learns from it.
- SQLite now runs in WAL mode, so the background download can write while pages are being read.

## Design decisions

- **One catalog table instead of seven.** Every item has the same feature columns (genres, tags,
  description). The recommender turns these into TF-IDF vectors, so items from different
  categories live in the same vector space. That is what makes cross-category recommendations
  (sci-fi movie → sci-fi book) possible.
- **Interests can be free text.** A user may add a title that is not in the catalog. `content_id`
  is then NULL, but its genres and tags still shape the user's interest profile.
- **Integrity is enforced by the database**, not just the code: unique email, category and rating
  CHECK constraints, one feedback row per user and item, foreign keys with `ON DELETE CASCADE`
  (deleting a user removes all their data) and `SET NULL` (deleting a catalog item keeps the user's
  interest entry but unlinks it).
