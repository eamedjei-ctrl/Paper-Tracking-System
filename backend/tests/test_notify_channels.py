"""Phase 6 notifications: notify() picks channels from preferences; SMS needs the organization's
permission and a valid phone; a failing provider never breaks a transfer. Fake providers only."""

import pytest

from app.integrations.email import MemoryEmailBackend
from app.integrations.sms import fit_sms, normalize_ghana_phone
from tests.factories import MOVES, add_user, create_document, signup, transfer

PREFS = "/api/v1/users/me/notification-preferences"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("0241234567", "233241234567"),
        ("024 123 4567", "233241234567"),
        ("+233 24 123 4567", "233241234567"),
        ("233241234567", "233241234567"),
        ("00233501234567", "233501234567"),
        ("241234567", "233241234567"),
        ("0201234567", "233201234567"),
        ("0311234567", None),  # landline-style prefix: not a mobile number
        ("12345", None),
        ("02412345678", None),  # too long
        ("abc0241234567", None),
        ("", None),
        (None, None),
    ],
)
def test_ghana_phone_normalization(raw, expected):
    assert normalize_ghana_phone(raw) == expected


def test_sms_text_fits_160_characters():
    assert len(fit_sms("x" * 300)) == 160


def _setup(client, sms_on: bool = True):
    owner = signup(client, org_name="Kumasi Office")
    a = add_user(client, owner["headers"], "staff")
    b = add_user(client, owner["headers"], "staff")
    if sms_on:
        client.patch("/api/v1/organization", json={"sms_enabled": True}, headers=owner["headers"])
    client.patch(PREFS, json={"phone": "024 123 4567"}, headers=b["headers"])
    doc = create_document(client, a["headers"], "Leave Request")
    return owner, a, b, doc


def test_transfer_notifies_in_app_email_and_sms_by_default(client, emails, sms_outbox):
    owner, a, b, doc = _setup(client)
    assert transfer(client, a["headers"], doc["id"], b["id"]).status_code == 201

    assert client.get("/api/v1/notifications/unread-count", headers=b["headers"]).json() == {"unread": 1}
    mail = [e for e in emails if e.to == b["email"]][-1]
    assert mail.subject == f"{doc['tracking_number']}: Leave Request was sent to you"
    assert "Kumasi Office" in mail.html and "Kumasi Office" in mail.text  # organization branding
    assert f"/documents/{doc['id']}" in mail.text
    assert len(sms_outbox) == 1
    sms = sms_outbox[0]
    assert sms.to == "233241234567" and len(sms.text) <= 160
    assert sms.text == (
        f"Paper Tracker: {doc['tracking_number']} 'Leave Request' was sent to you by S. Person. Please confirm receipt."
    )


def test_acknowledge_emails_sender_but_no_sms_by_default(client, emails, sms_outbox):
    owner, a, b, doc = _setup(client)
    client.patch(PREFS, json={"phone": "0241111111"}, headers=a["headers"])
    mv = transfer(client, a["headers"], doc["id"], b["id"]).json()
    sms_outbox.clear()
    client.post(f"{MOVES}/{mv['id']}/acknowledge", headers=b["headers"])
    assert any(e.to == a["email"] and "receipt confirmed" in e.subject for e in emails)
    assert sms_outbox == []  # SMS is off by default for "receipt confirmed"


def test_preferences_switch_channels_off_and_on(client, emails, sms_outbox):
    owner, a, b, doc = _setup(client)
    r = client.patch(
        PREFS,
        json={"preferences": [{"event": "document_sent", "email": False, "sms": False, "in_app": False}]},
        headers=b["headers"],
    )
    assert r.status_code == 200
    sent = next(p for p in r.json()["preferences"] if p["event"] == "document_sent")
    assert sent == {"event": "document_sent", "in_app": False, "email": False, "sms": False}
    emails.clear()
    transfer(client, a["headers"], doc["id"], b["id"])
    assert [e for e in emails if e.to == b["email"]] == [] and sms_outbox == []
    assert client.get("/api/v1/notifications/unread-count", headers=b["headers"]).json() == {"unread": 0}


def test_preferences_defaults_and_phone_validation(client):
    owner = signup(client)
    r = client.get(PREFS, headers=owner["headers"]).json()
    prefs = {p["event"]: p for p in r["preferences"]}
    assert prefs["document_sent"]["sms"] is True and prefs["overdue"]["sms"] is True
    assert prefs["transfer_acknowledged"] == {
        "event": "transfer_acknowledged",
        "in_app": True,
        "email": True,
        "sms": False,
    }
    assert r["sms_enabled_for_organization"] is False and r["phone"] is None
    bad = client.patch(PREFS, json={"phone": "12345"}, headers=owner["headers"])
    assert bad.status_code == 400 and bad.json()["error"]["code"] == "invalid_phone"
    ok = client.patch(PREFS, json={"phone": "+233 50 123 4567"}, headers=owner["headers"]).json()
    assert ok["phone"] == "233501234567"
    assert client.patch(PREFS, json={"phone": ""}, headers=owner["headers"]).json()["phone"] is None


def test_no_sms_when_organization_has_sms_disabled(client, emails, sms_outbox):
    owner, a, b, doc = _setup(client, sms_on=False)
    transfer(client, a["headers"], doc["id"], b["id"])
    assert sms_outbox == []
    assert any(e.to == b["email"] for e in emails)  # email still goes


def test_failing_email_and_sms_providers_never_break_a_transfer(client, monkeypatch, sms_outbox):
    owner, a, b, doc = _setup(client)

    def boom(self, message):
        raise ConnectionError("provider is down")

    from app.integrations.sms import MemorySmsBackend

    monkeypatch.setattr(MemoryEmailBackend, "send", boom)
    monkeypatch.setattr(MemorySmsBackend, "send", boom)
    r = transfer(client, a["headers"], doc["id"], b["id"])
    assert r.status_code == 201
    got = client.get(f"/api/v1/documents/{doc['id']}", headers=a["headers"]).json()
    assert got["pending_movement_id"] == r.json()["id"]  # the transfer is saved
    assert client.get("/api/v1/notifications/unread-count", headers=b["headers"]).json() == {"unread": 1}


def test_sms_is_counted_in_usage(client, db, sms_outbox):
    import uuid

    from sqlalchemy import select

    from app.models.usage import Usage
    from tests.factories import me

    owner, a, b, doc = _setup(client)
    transfer(client, a["headers"], doc["id"], b["id"])
    org_id = uuid.UUID(me(client, owner["headers"])["organization_id"])
    row = db.scalars(select(Usage).where(Usage.organization_id == org_id)).one()
    assert row.sms_sent == 1 and row.documents_created == 1


def test_invitation_and_password_reset_are_emailed(client, emails):
    owner = signup(client, org_name="Accra Office")
    assert emails[-1].to == owner["email"] and "Welcome" in emails[-1].subject  # welcome on signup
    r = client.post("/api/v1/invitations", json={"email": "new@example.com"}, headers=owner["headers"]).json()
    invite = emails[-1]
    assert invite.to == "new@example.com" and "Accra Office" in invite.subject and r["invite_url"] in invite.text
    client.post("/api/v1/auth/forgot-password", json={"email": owner["email"]})
    reset = emails[-1]
    assert (
        reset.to == owner["email"] and "reset-password?token=" in reset.text and "reset-password?token=" in reset.html
    )


def test_notifications_and_preferences_are_per_user_and_per_org(client):
    owner, a, b, doc = _setup(client)
    transfer(client, a["headers"], doc["id"], b["id"])
    other = signup(client)
    assert client.get("/api/v1/notifications", headers=other["headers"]).json()["total"] == 0
    assert client.get(PREFS, headers=other["headers"]).json()["phone"] is None  # not B's phone
