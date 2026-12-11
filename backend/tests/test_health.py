"""Health-check coverage for the skeleton."""


def test_health_returns_ok(client):
    """GET /api/health returns HTTP 200 and a status of ok."""
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}
