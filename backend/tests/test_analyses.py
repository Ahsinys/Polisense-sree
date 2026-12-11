"""PS-9 saved analyses.

A logged-in user can save a result, see their own rows newest first, and
delete only their own. Another user's id is a 404.
"""

from app.models import Analysis

_PASSWORD = "secret12"


def _register(client, email):
    response = client.post(
        "/api/register",
        json={"email": email, "password": _PASSWORD},
    )
    assert response.status_code == 201
    return response


def _body(**overrides):
    payload = {
        "user_id": 999,
        "change_percent": "10.00",
        "transport_impact": 300,
        "food_impact": 400,
        "fuel_impact": 500,
        "total_impact": 1200,
        "severity": "Low",
    }
    payload.update(overrides)
    return payload


def test_save_stores_the_result_for_the_logged_in_user(client, app):
    """POST saves the percent, impacts, total, severity, and a date."""
    assert client.post("/api/analyses", json=_body()).status_code == 401
    assert client.get("/api/analyses").status_code == 401

    registered = _register(client, "ali@example.com")
    ali_id = registered.get_json()["user"]["id"]

    saved = client.post("/api/analyses", json=_body())
    assert saved.status_code == 201
    analysis = saved.get_json()["analysis"]
    assert analysis["change_percent"] == "10.00"
    assert analysis["transport_impact"] == "300.00"
    assert analysis["food_impact"] == "400.00"
    assert analysis["fuel_impact"] == "500.00"
    assert analysis["total_impact"] == "1200.00"
    assert analysis["severity"] == "Low"
    assert isinstance(analysis["created_at"], str) and analysis["created_at"]

    with app.app_context():
        row = db_get(Analysis, analysis["id"])
        assert row.user_id == ali_id


def test_list_is_newest_first_and_only_that_users_rows(client, app):
    """GET returns the caller's analyses with the latest save first."""
    _register(client, "ali@example.com")
    older = client.post("/api/analyses", json=_body(change_percent=10))
    newer = client.post("/api/analyses", json=_body(change_percent=-5, severity="Medium", total_impact=-600))
    assert older.status_code == 201
    assert newer.status_code == 201

    listed = client.get("/api/analyses")
    assert listed.status_code == 200
    rows = listed.get_json()["analyses"]
    assert [row["change_percent"] for row in rows] == ["-5.00", "10.00"]
    assert rows[0]["severity"] == "Medium"
    assert rows[0]["total_impact"] == "-600.00"

    sara = app.test_client()
    _register(sara, "sara@example.com")
    assert sara.get("/api/analyses").get_json() == {"analyses": []}


def test_user_can_delete_their_own_analysis(client):
    """DELETE removes the caller's row."""
    _register(client, "ali@example.com")
    saved = client.post("/api/analyses", json=_body())
    analysis_id = saved.get_json()["analysis"]["id"]

    deleted = client.delete(f"/api/analyses/{analysis_id}")
    assert deleted.status_code == 200
    assert deleted.get_json() == {"status": "ok"}
    assert client.get("/api/analyses").get_json() == {"analyses": []}

    missing = client.delete(f"/api/analyses/{analysis_id}")
    assert missing.status_code == 404
    assert missing.get_json()["error"] == "No analysis was found."


def test_user_cannot_delete_someone_elses_analysis(client, app):
    """Another user's id returns 404 and the row stays."""
    _register(client, "ali@example.com")
    saved = client.post("/api/analyses", json=_body())
    analysis_id = saved.get_json()["analysis"]["id"]

    sara = app.test_client()
    _register(sara, "sara@example.com")
    rejected = sara.delete(f"/api/analyses/{analysis_id}")
    assert rejected.status_code == 404
    assert rejected.get_json()["error"] == "No analysis was found."

    assert client.get("/api/analyses").get_json()["analyses"][0]["id"] == analysis_id
    logged_out = sara.post("/api/logout")
    assert logged_out.status_code == 200
    assert sara.delete(f"/api/analyses/{analysis_id}").status_code == 401


def db_get(model, row_id):
    from app import db

    return db.session.get(model, row_id)
