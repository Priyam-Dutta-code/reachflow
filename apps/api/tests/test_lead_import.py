"""Manual add + CSV import: quota, dedupe, suppression, tenant scope."""
from app.db.models import Lead, LeadStatus, Unsubscribe, User
from tests.conftest import register_user


def _auth(response) -> dict:
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_manual_add_and_duplicate_rejected(client, db, mailbox):
    reg = register_user(client)
    headers = _auth(reg)

    created = client.post(
        "/api/leads", headers=headers,
        json={"name": "Maya", "email": "Maya@Kinetic.co", "company": "Kinetic"},
    )
    assert created.status_code == 201, created.text
    assert created.json()["email"] == "maya@kinetic.co"
    assert created.json()["source"] == "manual"

    dupe = client.post("/api/leads", headers=headers, json={"email": "maya@kinetic.co"})
    assert dupe.status_code == 409

    user = db.query(User).filter_by(email="user@example.com").one()
    db.refresh(user)
    assert user.leads_used == 1  # manual leads count against monthly quota


def test_import_dedupes_validates_and_suppresses(client, db, mailbox):
    reg = register_user(client)
    headers = _auth(reg)
    user = db.query(User).filter_by(email="user@example.com").one()
    db.add(Unsubscribe(user_id=user.id, email="gone@example.com", source="link"))
    db.commit()

    response = client.post(
        "/api/leads/import",
        headers=headers,
        json={"leads": [
            {"name": "A", "email": "a@x.co", "company": "X"},
            {"name": "A again", "email": "A@x.co"},
            {"name": "Bad", "email": "not-an-email"},
            {"name": "Gone", "email": "gone@example.com"},
            {"name": "B", "email": "b@y.co"},
        ]},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["added"] == 3
    assert body["duplicates_skipped"] == 1
    assert body["invalid_skipped"] == 1

    gone = db.query(Lead).filter_by(user_id=user.id, email="gone@example.com").one()
    assert gone.status == LeadStatus.unsubscribed  # can never be sent to

    db.refresh(user)
    assert user.leads_used == 3


def test_import_respects_quota(client, db, mailbox):
    reg = register_user(client)
    headers = _auth(reg)
    user = db.query(User).filter_by(email="user@example.com").one()
    user.leads_used = user.leads_quota - 1
    db.commit()

    response = client.post(
        "/api/leads/import",
        headers=headers,
        json={"leads": [{"email": "one@x.co"}, {"email": "two@x.co"}]},
    )
    assert response.status_code == 200, response.text
    assert response.json()["added"] == 1
    assert response.json()["quota_limited"] == 1
