"""PS-15 admin review of a submitted headline reading.

A signed-in user can submit a Pending record. Only an admin can approve,
correct, or reject it, and only while it is still Pending. The public list
returns Approved and Corrected rows.
"""

from datetime import date
from decimal import Decimal

from app import db
from app.models import Analysis, PetrolPrice, PolicyRecord, User
from scripts.make_admin import promote_to_admin

_PASSWORD = "secret12"
_READING = {
    "headline_text": "Petrol price raised by Rs 10 per litre",
    "direction": "increase",
    "value": 10,
    "unit": "rupees_per_litre",
    "change_percent": "4.00",
    "effective_date": "2024-12-16",
}


def _register(client, email):
    response = client.post(
        "/api/register",
        json={"email": email, "password": _PASSWORD},
    )
    assert response.status_code == 201


def _admin(client, email="review-admin@example.com"):
    _register(client, email)
    ok, message = promote_to_admin(email)
    assert ok, message


def _submit(client, body=None):
    return client.post("/api/policies", json=_READING if body is None else body)


def _user_id(email):
    return User.query.filter_by(email=email).one().id


def test_logged_out_calls_are_rejected(client):
    assert client.post("/api/policies", json=_READING).status_code == 401
    assert client.get("/api/policies/public").status_code == 401
    assert client.get("/api/admin/policies?state=Pending").status_code == 401
    assert client.post("/api/admin/policies/1/approve").status_code == 401
    assert client.post("/api/admin/policies/1/correct", json={}).status_code == 401
    assert client.post("/api/admin/policies/1/reject").status_code == 401
    for response in (
        client.post("/api/policies", json=_READING),
        client.get("/api/admin/policies?state=Pending"),
    ):
        assert response.get_json() == {"error": "Login required."}


def test_non_admin_gets_403_on_review_routes(client):
    _register(client, "reader@example.com")
    submitted = _submit(client)
    assert submitted.status_code == 201
    policy_id = submitted.get_json()["policy"]["id"]

    queue = client.get("/api/admin/policies?state=Pending")
    assert queue.status_code == 403
    assert queue.get_json() == {"error": "Admin access is required."}

    approve = client.post(f"/api/admin/policies/{policy_id}/approve")
    correct = client.post(
        f"/api/admin/policies/{policy_id}/correct",
        json={"direction": "decrease", "value": 5, "unit": "percent"},
    )
    reject = client.post(f"/api/admin/policies/{policy_id}/reject")
    assert approve.status_code == 403
    assert correct.status_code == 403
    assert reject.status_code == 403
    assert db.session.get(PolicyRecord, policy_id).state == "Pending"


def test_submit_saves_pending_and_ignores_a_forged_state(client):
    _register(client, "submitter@example.com")
    forged = dict(_READING)
    forged["state"] = "Approved"
    forged["reviewer_id"] = 99
    response = _submit(client, forged)
    assert response.status_code == 201
    body = response.get_json()["policy"]
    assert body["state"] == "Pending"
    assert body["reviewer_id"] is None
    assert body["reviewed_at"] is None
    assert body["submitted_by"] == _user_id("submitter@example.com")
    assert body["headline_text"] == _READING["headline_text"]
    assert body["value"] == "10.00"
    assert body["change_percent"] == "4.00"
    assert body["effective_date"] == "2024-12-16"
    assert Analysis.query.count() == 0
    assert PetrolPrice.query.count() == 0


def test_invalid_fields_are_rejected(client):
    _register(client, "fields@example.com")
    cases = [
        ({**_READING, "headline_text": "  "}, "headline_text is required."),
        ({**_READING, "direction": "sideways"}, "direction must be increase or decrease."),
        ({**_READING, "value": 0}, "value must be a positive number."),
        ({**_READING, "unit": "litres"}, "unit must be rupees_per_litre or percent."),
        ({**_READING, "change_percent": "-4.00"}, "change_percent must be positive for an increase."),
        (
            {**_READING, "effective_date": "16 December 2024"},
            "effective_date must be a date in YYYY-MM-DD form.",
        ),
    ]
    for body, message in cases:
        response = _submit(client, body)
        assert response.status_code == 400, message
        assert response.get_json() == {"error": message}
    assert PolicyRecord.query.count() == 0


def test_admin_reviews_once_and_public_list_hides_pending_and_rejected(client, app):
    _register(client, "person@example.com")
    _admin(client, "editor@example.com")

    first = _submit(client, {**_READING, "headline_text": "Keep pending"})
    second = _submit(client, {**_READING, "headline_text": "Approve this"})
    third = _submit(client, {**_READING, "headline_text": "Reject this"})
    fourth = _submit(
        client,
        {
            **_READING,
            "headline_text": "Correct this",
            "direction": "decrease",
            "change_percent": "-4.00",
        },
    )
    assert first.status_code == 201
    assert second.status_code == 201
    assert third.status_code == 201
    assert fourth.status_code == 201

    ids = {
        "pending": first.get_json()["policy"]["id"],
        "approved": second.get_json()["policy"]["id"],
        "rejected": third.get_json()["policy"]["id"],
        "corrected": fourth.get_json()["policy"]["id"],
    }

    queue = client.get("/api/admin/policies?state=Pending")
    assert queue.status_code == 200
    queued_ids = [item["id"] for item in queue.get_json()["policies"]]
    assert queued_ids == sorted(ids.values(), reverse=True)

    approved = client.post(f"/api/admin/policies/{ids['approved']}/approve")
    assert approved.status_code == 200
    assert approved.get_json()["policy"]["state"] == "Approved"
    assert approved.get_json()["policy"]["reviewer_id"] == _user_id("editor@example.com")
    assert approved.get_json()["policy"]["reviewed_at"]

    rejected = client.post(f"/api/admin/policies/{ids['rejected']}/reject")
    assert rejected.status_code == 200
    assert rejected.get_json()["policy"]["state"] == "Rejected"
    assert rejected.get_json()["policy"]["reviewer_id"] == _user_id("editor@example.com")
    assert rejected.get_json()["policy"]["reviewed_at"]

    corrected = client.post(
        f"/api/admin/policies/{ids['corrected']}/correct",
        json={"direction": "decrease", "value": "5", "unit": "percent"},
    )
    assert corrected.status_code == 200
    corrected_body = corrected.get_json()["policy"]
    assert corrected_body["state"] == "Corrected"
    assert corrected_body["direction"] == "decrease"
    assert corrected_body["value"] == "5.00"
    assert corrected_body["unit"] == "percent"
    assert corrected_body["change_percent"] == "-5.00"
    assert corrected_body["reviewer_id"] == _user_id("editor@example.com")
    assert corrected_body["reviewed_at"]

    again = client.post(f"/api/admin/policies/{ids['approved']}/approve")
    assert again.status_code == 400
    assert again.get_json() == {"error": "Only a pending record can be reviewed."}
    still = client.post(f"/api/admin/policies/{ids['rejected']}/correct", json={
        "direction": "increase",
        "value": 1,
        "unit": "percent",
    })
    assert still.status_code == 400
    with app.app_context():
        assert db.session.get(PolicyRecord, ids["approved"]).state == "Approved"
        assert db.session.get(PolicyRecord, ids["rejected"]).state == "Rejected"
        assert db.session.get(PolicyRecord, ids["pending"]).state == "Pending"

    public = client.get("/api/policies/public")
    assert public.status_code == 200
    public_rows = public.get_json()["policies"]
    public_states = {row["id"]: row["state"] for row in public_rows}
    assert ids["pending"] not in public_states
    assert ids["rejected"] not in public_states
    assert public_states[ids["approved"]] == "Approved"
    assert public_states[ids["corrected"]] == "Corrected"
    assert [row["state"] for row in public_rows] == ["Corrected", "Approved"]


def test_rupee_correction_uses_the_latest_stored_price(client, app):
    _admin(client, "price-admin@example.com")
    submitted = _submit(client)
    policy_id = submitted.get_json()["policy"]["id"]
    with app.app_context():
        db.session.add(
            PetrolPrice(effective_date=date(2024, 1, 1), price_per_litre=Decimal("200"))
        )
        db.session.add(
            PetrolPrice(effective_date=date(2024, 6, 1), price_per_litre=Decimal("250"))
        )
        db.session.commit()
    response = client.post(
        f"/api/admin/policies/{policy_id}/correct",
        json={"direction": "increase", "value": 25, "unit": "rupees_per_litre"},
    )
    assert response.status_code == 200
    assert response.get_json()["policy"]["change_percent"] == "10.00"
