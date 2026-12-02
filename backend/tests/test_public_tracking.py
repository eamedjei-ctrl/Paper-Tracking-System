"""Public tracking: no login, minimal information, never staff names or remarks."""

from app.core.rate_limit import limiter
from tests.factories import add_user, change_status, create_department, create_document, me, signup, transfer

PUBLIC = "/api/v1/public/track"


def test_public_tracking_shows_only_safe_fields(client):
    owner = signup(client, org_name="Kido Ltd")
    h = owner["headers"]
    staff = add_user(client, h, "staff")
    dept = create_department(client, h, "Registry")
    doc = create_document(client, h, "Transcript request", department_id=dept["id"], description="private notes")
    change_status(client, h, doc["id"], "in_review", remarks="SECRET-REMARK checking")
    transfer(client, h, doc["id"], staff["id"], remarks="SECRET-TRANSFER-NOTE")

    client.cookies.clear()
    r = client.get(f"{PUBLIC}/{doc['tracking_number'].lower()}")  # no login, any case
    assert r.status_code == 200
    body = r.json()
    assert body["tracking_number"] == doc["tracking_number"] and body["status"] == "in_review"
    assert body["organization_name"] == "Kido Ltd" and body["current_department"] == "Registry"
    assert [s["status"] for s in body["timeline"]] == ["received", "in_review"]
    assert set(body) == {
        "tracking_number", "status", "status_label", "last_updated", "is_confidential",
        "title", "organization_name", "current_department", "timeline",
    }  # fmt: skip
    text = r.text
    for secret in (
        "SECRET-REMARK",
        "SECRET-TRANSFER-NOTE",
        "private notes",
        me(client, h)["full_name"],
        "Staff Person",
    ):
        assert secret not in text
    assert "holder" not in text and "remarks" not in text and "@" not in text


def test_confidential_shows_only_number_status_and_date(client):
    owner = signup(client)
    doc = create_document(client, owner["headers"], "Top secret", is_confidential=True)
    body = client.get(f"{PUBLIC}/{doc['tracking_number']}").json()
    assert set(body) == {"tracking_number", "status", "status_label", "last_updated", "is_confidential"}
    assert "Top secret" not in str(body)


def test_unknown_disabled_or_deleted_is_friendly_404(client):
    owner = signup(client)
    h = owner["headers"]
    doc = create_document(client, h)
    r = client.get(f"{PUBLIC}/NOPE-2026-9999")
    assert r.status_code == 404 and r.json()["error"]["code"] == "tracking_not_found"
    assert "check the number" in r.json()["error"]["message"]

    client.patch("/api/v1/organization", json={"public_tracking_enabled": False}, headers=h)
    assert client.get(f"{PUBLIC}/{doc['tracking_number']}").status_code == 404
    client.patch("/api/v1/organization", json={"public_tracking_enabled": True}, headers=h)
    assert client.get(f"{PUBLIC}/{doc['tracking_number']}").status_code == 200
    client.delete(f"/api/v1/documents/{doc['id']}", headers=h)
    assert client.get(f"{PUBLIC}/{doc['tracking_number']}").status_code == 404


def test_public_tracking_is_rate_limited(client, monkeypatch):
    monkeypatch.setattr(limiter, "enabled", True)
    limiter.reset()
    codes = [client.get(f"{PUBLIC}/NOPE-2026-0001").status_code for _ in range(21)]
    limiter.reset()
    assert codes[:20] == [404] * 20 and codes[20] == 429
