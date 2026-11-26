def test_health_check(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_db_status_lists_all_tables_and_seeded_catalog(client):
    body = client.get("/api/system/db-status").json()
    assert body["table_count"] == 9
    assert set(body["tables"]) == {
        "users", "user_profiles", "user_interests", "content_items",
        "feedback", "favorites", "recommendation_history", "library_items", "library_sync",
    }
    assert body["tables"]["content_items"] >= 95
    assert body["tables"]["users"] == 0


def test_catalog_meets_minimum_sizes(client, auth):
    stats = client.get("/api/content/stats", headers=auth).json()
    assert stats["movie"] + stats["series"] >= 20
    assert stats["book"] >= 15
    assert stats["music"] >= 15
    assert stats["anime"] >= 10
    assert stats["game"] >= 10
    assert stats["hobby"] >= 15
