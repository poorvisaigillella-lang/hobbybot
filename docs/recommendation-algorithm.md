# HobbyBot Recommendation Algorithm

HobbyBot uses **content-based filtering**: it recommends items whose *content* (genres, themes,
creator, description) is similar to what the user already likes. Code: `backend/app/recommender/`.

## Step 1 – Collect user signals (`profile.py`)

| Signal | Weight w |
|---|---|
| Interest entry, 5★ / 4★ / 3★ / 2★ / 1★ | +1.0 / +0.7 / +0.3 / −0.4 / −0.8 |
| Interest entry without rating | +0.6 |
| Like / Dislike | +1.0 / −1.0 |
| Favourite | +0.9 |
| Marked as consumed (no other feedback) | +0.3 |
| Favourite genres for a category | +0.7 |
| Music mood / gaming style preference | +0.5 |
| Favourite creators (directors, authors, artists) | +0.5 |
| Preferred languages (e.g. Hindi → bollywood/india tags) | +0.35 |
| Free-text "anything else you enjoy" from the profile | +0.4 |

## Step 2 – Extract features (`features.py`, `engine.py`)

Each catalog item becomes a text document. Genres are repeated 3×, tags 2×, then the creator, title
and description are added. Multi-word terms become single tokens (`time travel` → `time_travel`), so
`sci_fi` on a movie and on a book are the same feature.

A **TF-IDF** vectorizer (scikit-learn, English stop-words removed, sub-linear TF) turns every document
into a vector:

    tfidf(t, d) = (1 + log tf(t, d)) × idf(t),    idf(t) = ln((1 + N) / (1 + df(t))) + 1

Each row is L2-normalised, so the **cosine similarity** of two vectors is just their dot product:

    cos(a, b) = (a · b) / (‖a‖ ‖b‖) = a · b

## Step 3 – Build the user interest profile

Every signal k gives a vector v_k: the item's own TF-IDF row, or (for free-text interests and
favourite genres) the vectorizer applied to its genres/tags. The profile is the weighted sum:

    P = normalise( max(0, Σ_k w_k · v_k) )

Dislikes and low ratings subtract from the profile. A genre/keyword weight table W[g] is built from the
same signals.

## Steps 4–5 – Compare and score every item (`recommend.py`)

    content_i = cos(P, x_i)
    genre_i   = mean over item genres/tags g of  min(1, W[g] / max W)
    liked_i   = clip( max_k cos(s_k, x_i) − 0.5 × max_j cos(d_j, x_i), 0, 1 )

    score_i = 0.60 × content_i + 0.25 × genre_i + 0.15 × liked_i  (+ 0.05 if the item's category is one the
                                                                    user picked in onboarding and content_i > 0)

- `content` checks whether the item fits the user's overall taste.
- `genre` is weighted genre and keyword matching.
- `liked` checks closeness to the single most similar liked thing, with a penalty for closeness to
  disliked things.

## Step 6 – Rank and filter

Items the user already consumed, disliked, saved or listed as an interest are removed. The rest are
sorted by score; items scoring below 0.05 are dropped. Each result gets a reason, taken from the
liked item it is most similar to and the genres/tags they share.

## Step 7 – Display

The UI shows the reason and the score on each card. Hovering the score shows the three components.
Every recommendation shown is saved in `recommendation_history`.

## Step 8 – Feedback loop

Likes, dislikes, ratings, favourites and "consumed" marks are new signals. The next request rebuilds P,
so recommendations change immediately.

## Cross-category recommendations

For each item, HobbyBot finds the most similar liked signal that belongs to a **different** kind of
category (movies/series count as one kind):

    cross_i = 0.7 × max_{k : group(k) ≠ group(i)} cos(s_k, x_i) + 0.3 × genre_i

Examples from the sample data:
- *Interstellar* (movie) → *Project Hail Mary* (book), *No Man's Sky* (game), *Astronomy & Stargazing* (hobby)
- *Knives Out* (movie) → *Murder on the Orient Express* (book), *Among Us* (game)
- *Tum Hi Ho* (romantic song) → *The Notebook* (movie)
- *Photography* (hobby) → *Travelling*, *Hiking & Trekking*

## Discover Something New

Rewards relevance plus novelty, so suggestions stay sensible but come from new territory:

    discover_i = 0.5 × (content_i / max content) + 0.3 × novelty_i + 0.2 × [category never explored]
    novelty_i  = share of the item's genres that the user has never shown interest in

## Chatbot (`backend/app/chatbot/bot.py`)

The chatbot is rule-based. It detects categories ("books", "watch"), genres and moods ("mystery",
"romantic", "bored", "stressed"), and catalog titles ("Interstellar"). It then calls the same
recommender: similar-to-title, by category/genre, hobby, discover, or profile summary. If no rule
matches, it searches the catalog by TF-IDF similarity to the whole message.

## Titles from online search

When a user picks a title from autocomplete (Wikipedia/TMDB, TVMaze, Open Library, iTunes, Kitsu or Steam),
the external genres are mapped onto HobbyBot's vocabulary. For example, "Science Fiction",
"Sci-Fi & Fantasy" and "Fiction / Science Fiction" all become `sci-fi`
(`app/services/external/genres.py`). Themes such as "time travel" or "boarding school" found in the
description become tags. The title is then added to the catalog, so it gets a TF-IDF vector like every
other item.

Example (the `riya@example.com` test account): Stranger Things + Dark + Wednesday make mystery,
supernatural and sci-fi the strongest features of the profile. The top movie/series picks are Knives Out,
Get Out, Gone Girl and Inception. The top anime are Steins;Gate and Death Note (cross-category). The
three watched shows are never recommended.

## Cold start

A brand-new user with no signals gets no fake or hard-coded picks. Instead, they see a message asking
them to add interests, and a button that takes them there.
