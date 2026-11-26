"""End-to-end user journey through the API: interests -> recommendations -> feedback -> chat."""
from tests.conftest import register


def titles(response_json) -> list[str]:
    return [r["item"]["title"] for r in response_json["items"]]


def find_id(client, headers, title):
    items = client.get("/api/content", params={"q": title}, headers=headers).json()["items"]
    return next(i["id"] for i in items if i["title"] == title)


def test_new_user_gets_clear_message_not_fake_recommendations(client, auth):
    body = client.get("/api/recommendations", headers=auth).json()
    assert body["personalized"] is False
    assert body["items"] == []
    assert "Add a few" in body["message"]


def test_profile_and_interest_crud(client, auth):
    profile = client.put("/api/profile", json={"favorite_genres": {"movie": ["Sci-Fi", "sci-fi", "Drama"]},
                                               "preferences": {"music_mood": "calm"}}, headers=auth).json()
    assert profile["favorite_genres"]["movie"] == ["sci-fi", "drama"]  # cleaned and de-duplicated
    assert client.put("/api/profile", json={"favorite_genres": {"podcast": ["x"]}}, headers=auth).status_code == 422

    created = client.post("/api/interests", json={"category": "movie", "title": "interstellar", "rating": 5},
                          headers=auth).json()
    assert created["content_id"] is not None          # linked to the catalog
    assert "sci-fi" in created["genres"]               # genres filled in from the catalog
    assert client.post("/api/interests", json={"category": "movie", "title": "Interstellar"},
                       headers=auth).status_code == 409

    custom = client.post("/api/interests", json={"category": "book", "title": "My Indie Novel",
                                                  "genres": ["Mystery"], "rating": 4}, headers=auth).json()
    assert custom["content_id"] is None and custom["genres"] == ["mystery"]

    edited = client.put(f"/api/interests/{custom['id']}", json={"category": "book", "title": "My Indie Novel",
                                                                 "genres": ["mystery"], "rating": 2}, headers=auth)
    assert edited.json()["rating"] == 2
    assert client.put(f"/api/interests/{custom['id']}", json={"category": "book", "title": "X", "rating": 9},
                      headers=auth).status_code == 422
    assert client.delete(f"/api/interests/{custom['id']}", headers=auth).status_code == 204
    assert len(client.get("/api/interests", headers=auth).json()) == 1


def test_recommendations_are_personal_and_cross_category(client, auth):
    client.post("/api/interests", json={"category": "movie", "title": "Interstellar", "rating": 5}, headers=auth)
    client.post("/api/interests", json={"category": "movie", "title": "Inception", "rating": 5}, headers=auth)

    recs = client.get("/api/recommendations", headers=auth).json()
    assert recs["personalized"] is True
    assert "Interstellar" not in titles(recs) and "Inception" not in titles(recs)  # already watched
    top = recs["items"][0]
    assert set(top["breakdown"]) == {"content_similarity", "genre_match", "liked_similarity"}
    assert top["reason"]

    books = titles(client.get("/api/recommendations", params={"category": "book"}, headers=auth).json())
    assert any(b in books[:4] for b in ["Dune", "Project Hail Mary", "The Hitchhiker's Guide to the Galaxy"])

    cross = client.get("/api/recommendations/cross-category", headers=auth).json()
    assert cross["items"], "expected cross-category picks"
    assert all(r["item"]["category"] not in {"movie", "series"} for r in cross["items"])

    # A different user with different taste gets different recommendations
    other = register(client, email="ravi@example.com", name="Ravi")
    client.post("/api/interests", json={"category": "book", "title": "Pride and Prejudice", "rating": 5}, headers=other)
    client.post("/api/interests", json={"category": "music", "title": "Perfect", "rating": 5}, headers=other)
    other_recs = titles(client.get("/api/recommendations", headers=other).json())
    assert other_recs[:5] != titles(recs)[:5]


def test_feedback_changes_recommendations(client, auth):
    client.post("/api/interests", json={"category": "movie", "title": "Interstellar", "rating": 5}, headers=auth)
    before = titles(client.get("/api/recommendations", params={"category": "book", "limit": 20}, headers=auth).json())

    dune = find_id(client, auth, "Dune")
    status = client.put(f"/api/feedback/{dune}", json={"consumed": True, "rating": 4}, headers=auth).json()
    assert status["consumed"] is True and status["rating"] == 4
    after = titles(client.get("/api/recommendations", params={"category": "book", "limit": 20}, headers=auth).json())
    assert "Dune" in before and "Dune" not in after  # consumed items are never recommended

    # Liking romance items pulls romance books up the list
    pos_before = after.index("Pride and Prejudice") if "Pride and Prejudice" in after else 99
    for title in ["The Notebook", "La La Land", "Perfect"]:
        client.put(f"/api/feedback/{find_id(client, auth, title)}", json={"reaction": "like"}, headers=auth)
    later = titles(client.get("/api/recommendations", params={"category": "book", "limit": 20}, headers=auth).json())
    assert later.index("Pride and Prejudice") < pos_before

    # Disliking removes the item
    hobbit = find_id(client, auth, "The Hobbit")
    client.put(f"/api/feedback/{hobbit}", json={"reaction": "dislike"}, headers=auth)
    assert "The Hobbit" not in titles(client.get("/api/recommendations", params={"category": "book", "limit": 20},
                                                 headers=auth).json())
    # Clearing a reaction works
    assert client.put(f"/api/feedback/{hobbit}", json={"reaction": None}, headers=auth).json()["reaction"] is None


def test_favorites_and_explore(client, auth):
    item = find_id(client, auth, "Sherlock")
    assert client.post(f"/api/favorites/{item}", headers=auth).json()["favorite"] is True
    client.post(f"/api/favorites/{item}", headers=auth)  # adding twice is harmless
    favs = client.get("/api/favorites", headers=auth).json()
    assert [f["title"] for f in favs] == ["Sherlock"] and favs[0]["status"]["favorite"] is True
    assert client.delete(f"/api/favorites/{item}", headers=auth).json()["favorite"] is False
    assert client.get("/api/favorites", headers=auth).json() == []

    mystery_books = client.get("/api/content", params={"category": "book", "genre": "mystery"}, headers=auth).json()
    assert mystery_books["total"] >= 4
    assert all(i["category"] == "book" and "mystery" in i["genres"] for i in mystery_books["items"])
    assert "mystery" in client.get("/api/content/genres", params={"category": "book"}, headers=auth).json()

    detail = client.get(f"/api/content/{item}", headers=auth).json()
    assert detail["similar"] and detail["similar"][0]["item"]["id"] != item
    assert client.get("/api/content/99999", headers=auth).status_code == 404


def test_dashboard(client, auth):
    empty = client.get("/api/recommendations/dashboard", headers=auth).json()
    assert empty["personalized"] is False and empty["message"]

    client.post("/api/interests", json={"category": "hobby", "title": "Photography"}, headers=auth)
    client.post("/api/interests", json={"category": "anime", "title": "Death Note", "rating": 5}, headers=auth)
    body = client.get("/api/recommendations/dashboard", headers=auth).json()
    assert body["personalized"] is True
    assert body["hobbies"] == ["Photography"]
    assert body["stats"]["interests"] == 2
    assert set(body["sections"]) == {"watch", "books", "music", "anime_games", "hobbies", "cross", "discover"}
    hobby_titles = [r["item"]["title"] for r in body["sections"]["hobbies"]]
    assert "Photography" not in hobby_titles
    assert any(t in hobby_titles for t in ["Travelling", "Hiking & Trekking", "Drawing & Painting"])


def chat(client, headers, message):
    response = client.post("/api/chat", json={"message": message}, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def test_chatbot(client, auth):
    hello = chat(client, auth, "hi")
    assert "Asha" in hello["reply"] and hello["suggestions"]

    similar = chat(client, auth, "Recommend a movie similar to Interstellar")
    assert "Interstellar" in similar["reply"]
    assert similar["items"] and all(r["item"]["category"] == "movie" for r in similar["items"])

    books = chat(client, auth, "Suggest some mystery books")
    assert books["items"] and all(r["item"]["category"] == "book" for r in books["items"])
    assert all("mystery" in r["item"]["genres"] for r in books["items"])

    # Personalised answers once the user has interests
    client.post("/api/interests", json={"category": "music", "title": "Tum Hi Ho", "rating": 5}, headers=auth)
    songs = chat(client, auth, "Recommend songs based on my music taste")
    assert songs["items"] and all(r["item"]["category"] == "music" for r in songs["items"])
    assert "Tum Hi Ho" not in [r["item"]["title"] for r in songs["items"]]

    weekend = chat(client, auth, "What should I watch this weekend?")
    assert weekend["items"] and all(r["item"]["category"] in {"movie", "series"} for r in weekend["items"])

    hobby = chat(client, auth, "Suggest a new hobby based on my interests")
    assert hobby["items"] and all(r["item"]["category"] == "hobby" for r in hobby["items"])

    assert chat(client, auth, "I'm feeling stressed")["items"]
    assert chat(client, auth, "what do I like?")["items"]
    assert chat(client, auth, "surprise me")["items"]
    assert "didn't quite get" in chat(client, auth, "qwxz blorp")["reply"]
