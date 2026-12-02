"""Transfers: send, acknowledge, reject, cancel, history and the all-or-nothing transaction."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update

from app.main import app
from app.models.document import Document
from app.models.movement import Movement
from app.models.notification import Notification
from app.services import audit
from app.services.movement import humanize
from tests.factories import (
    DOCS,
    MOVES,
    add_user,
    change_status,
    create_department,
    create_document,
    set_department,
    signup,
    transfer,
)


@pytest.fixture
def team(client):
    """An owner, two staff (A and B, B in the Finance department) and a document held by A."""
    owner = signup(client)
    a = add_user(client, owner["headers"], "staff")
    b = add_user(client, owner["headers"], "staff")
    finance = create_department(client, owner["headers"], "Finance")
    set_department(client, owner["headers"], b["id"], finance["id"])
    doc = create_document(client, a["headers"], "Contract")
    return {"owner": owner, "a": a, "b": b, "finance": finance, "doc": doc}


def _doc(client, headers, doc_id):
    return client.get(f"{DOCS}/{doc_id}", headers=headers).json()


def test_holder_transfers_and_holder_changes_only_on_acknowledge(client, team):
    a, b, doc = team["a"], team["b"], team["doc"]
    r = transfer(client, a["headers"], doc["id"], b["id"], remarks="Please sign")
    assert r.status_code == 201, r.text
    mv = r.json()
    assert mv["status"] == "pending" and mv["to_department_id"] == team["finance"]["id"]
    assert mv["to_department_name"] == "Finance" and mv["from_user_name"] == "Staff Person"

    # Sent, but NOT yet received: A is still the holder
    d = _doc(client, a["headers"], doc["id"])
    assert d["current_holder_id"] == a["id"] and d["pending_movement_id"] == mv["id"]

    # B sees it waiting; A sees it as sent
    assert [m["id"] for m in client.get(f"{MOVES}/pending", headers=b["headers"]).json()["items"]] == [mv["id"]]
    assert [m["id"] for m in client.get(f"{MOVES}/sent", headers=a["headers"]).json()["items"]] == [mv["id"]]
    assert client.get(f"{MOVES}/pending", headers=a["headers"]).json()["total"] == 0

    r = client.post(f"{MOVES}/{mv['id']}/acknowledge", headers=b["headers"])
    assert r.status_code == 200 and r.json()["status"] == "acknowledged"
    d = _doc(client, b["headers"], doc["id"])
    assert d["current_holder_id"] == b["id"]
    assert d["current_department_id"] == team["finance"]["id"]
    assert d["pending_movement_id"] is None and d["last_moved_at"] is not None
    assert client.get(f"{MOVES}/pending", headers=b["headers"]).json()["total"] == 0


def test_non_holder_staff_cannot_transfer_but_admin_can(client, team):
    other = add_user(client, team["owner"]["headers"], "staff")
    r = transfer(client, other["headers"], team["doc"]["id"], team["b"]["id"])
    assert r.status_code == 403
    assert transfer(client, team["owner"]["headers"], team["doc"]["id"], team["b"]["id"]).status_code == 201


def test_only_recipient_can_acknowledge_or_reject(client, team):
    mv = transfer(client, team["a"]["headers"], team["doc"]["id"], team["b"]["id"]).json()
    for who in (team["a"], team["owner"]):
        assert client.post(f"{MOVES}/{mv['id']}/acknowledge", headers=who["headers"]).status_code == 403
        r = client.post(f"{MOVES}/{mv['id']}/reject", json={"reason": "no"}, headers=who["headers"])
        assert r.status_code == 403


def test_reject_keeps_holder_and_needs_reason(client, team):
    a, b, doc = team["a"], team["b"], team["doc"]
    mv = transfer(client, a["headers"], doc["id"], b["id"]).json()
    assert client.post(f"{MOVES}/{mv['id']}/reject", json={}, headers=b["headers"]).status_code == 422
    r = client.post(f"{MOVES}/{mv['id']}/reject", json={"reason": "Wrong office"}, headers=b["headers"])
    assert r.status_code == 200
    assert r.json()["status"] == "rejected" and r.json()["rejection_reason"] == "Wrong office"
    d = _doc(client, a["headers"], doc["id"])
    assert d["current_holder_id"] == a["id"] and d["pending_movement_id"] is None
    # can't acknowledge a rejected transfer
    assert client.post(f"{MOVES}/{mv['id']}/acknowledge", headers=b["headers"]).status_code == 409


def test_second_transfer_blocked_while_pending(client, team):
    other = add_user(client, team["owner"]["headers"], "staff")
    assert transfer(client, team["a"]["headers"], team["doc"]["id"], team["b"]["id"]).status_code == 201
    r = transfer(client, team["a"]["headers"], team["doc"]["id"], other["id"])
    assert r.status_code == 409 and r.json()["error"]["code"] == "transfer_pending"


def test_cancel_before_ack_works_and_after_ack_fails(client, team):
    a, b, doc = team["a"], team["b"], team["doc"]
    mv = transfer(client, a["headers"], doc["id"], b["id"]).json()
    assert client.post(f"{MOVES}/{mv['id']}/cancel", headers=b["headers"]).status_code == 403  # not the sender
    r = client.post(f"{MOVES}/{mv['id']}/cancel", headers=a["headers"])
    assert r.status_code == 200 and r.json()["status"] == "cancelled"
    assert _doc(client, a["headers"], doc["id"])["pending_movement_id"] is None

    mv2 = transfer(client, a["headers"], doc["id"], b["id"]).json()  # can send again now
    client.post(f"{MOVES}/{mv2['id']}/acknowledge", headers=b["headers"])
    r = client.post(f"{MOVES}/{mv2['id']}/cancel", headers=a["headers"])
    assert r.status_code == 409 and r.json()["error"]["code"] == "transfer_not_pending"
    assert client.post(f"{MOVES}/{mv2['id']}/cancel", headers=team["owner"]["headers"]).status_code == 409


def test_admin_can_cancel(client, team):
    mv = transfer(client, team["a"]["headers"], team["doc"]["id"], team["b"]["id"]).json()
    assert client.post(f"{MOVES}/{mv['id']}/cancel", headers=team["owner"]["headers"]).status_code == 200


def test_blocked_transfers(client, team):
    owner, a, b, doc = team["owner"], team["a"], team["b"], team["doc"]
    # to the current holder
    r = transfer(client, a["headers"], doc["id"], a["id"])
    assert r.status_code == 400 and r.json()["error"]["code"] == "recipient_is_holder"
    # to an inactive user
    gone = add_user(client, owner["headers"], "staff")
    client.patch(f"/api/v1/users/{gone['id']}", json={"is_active": False}, headers=owner["headers"])
    r = transfer(client, a["headers"], doc["id"], gone["id"])
    assert r.status_code == 400 and r.json()["error"]["code"] == "recipient_inactive"
    # to nobody
    assert transfer(client, a["headers"], doc["id"], str(uuid.uuid4())).status_code == 404
    # archived documents
    for s in ("in_review", "approved", "archived"):
        change_status(client, a["headers"], doc["id"], s)
    r = transfer(client, a["headers"], doc["id"], b["id"])
    assert r.status_code == 409 and r.json()["error"]["code"] == "document_archived"


def test_new_due_date_applies_on_acknowledge(client, team):
    a, b, doc = team["a"], team["b"], team["doc"]
    mv = transfer(client, a["headers"], doc["id"], b["id"], due_date="2031-05-01").json()
    assert _doc(client, a["headers"], doc["id"])["due_date"] is None
    client.post(f"{MOVES}/{mv['id']}/acknowledge", headers=b["headers"])
    assert _doc(client, b["headers"], doc["id"])["due_date"] == "2031-05-01"


def test_transfer_rolls_back_completely_if_something_fails(client, team, db, monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("audit storage exploded")

    monkeypatch.setattr(audit, "log_action", broken)  # fails at step c), after a) and b)
    with TestClient(app, raise_server_exceptions=False) as c:
        r = transfer(c, team["a"]["headers"], team["doc"]["id"], team["b"]["id"])
    assert r.status_code == 500
    doc_id = uuid.UUID(team["doc"]["id"])
    assert db.scalar(select(func.count()).select_from(Movement)) == 0  # no movement saved
    assert db.get(Document, doc_id).pending_movement_id is None  # document untouched
    assert db.scalar(select(func.count()).where(Notification.user_id == uuid.UUID(team["b"]["id"]))) == 0


def test_notifications_are_sent(client, team):
    a, b, doc = team["a"], team["b"], team["doc"]
    mv = transfer(client, a["headers"], doc["id"], b["id"]).json()
    note = client.get("/api/v1/notifications", headers=b["headers"]).json()["items"][0]
    assert note["message"] == f"Staff Person sent you Contract ({doc['tracking_number']})"
    assert note["link"] == f"/documents/{doc['id']}"
    client.post(f"{MOVES}/{mv['id']}/acknowledge", headers=b["headers"])
    note = client.get("/api/v1/notifications", headers=a["headers"]).json()["items"][0]
    assert note["message"] == f"Staff Person confirmed receipt of {doc['tracking_number']}"


def test_recipient_can_see_confidential_document_being_sent(client, team):
    a, b = team["a"], team["b"]
    secret = create_document(client, a["headers"], "Secret", is_confidential=True)
    assert client.get(f"{DOCS}/{secret['id']}", headers=b["headers"]).status_code == 404
    mv = transfer(client, a["headers"], secret["id"], b["id"]).json()
    assert client.get(f"{DOCS}/{secret['id']}", headers=b["headers"]).status_code == 200
    assert client.get(f"{MOVES}/pending", headers=b["headers"]).json()["total"] == 1
    client.post(f"{MOVES}/{mv['id']}/reject", json={"reason": "Not mine"}, headers=b["headers"])
    assert client.get(f"{DOCS}/{secret['id']}", headers=b["headers"]).status_code == 404  # access ends


def test_history_order_names_and_times(client, team, db):
    owner, a, b, doc = team["owner"], team["a"], team["b"], team["doc"]
    c = add_user(client, owner["headers"], "staff")
    m1 = transfer(client, a["headers"], doc["id"], b["id"], remarks="first").json()
    client.post(f"{MOVES}/{m1['id']}/acknowledge", headers=b["headers"])
    m2 = transfer(client, b["headers"], doc["id"], c["id"], remarks="second").json()
    client.post(f"{MOVES}/{m2['id']}/acknowledge", headers=c["headers"])
    m3 = transfer(client, c["headers"], doc["id"], a["id"]).json()
    client.post(f"{MOVES}/{m3['id']}/reject", json={"reason": "busy"}, headers=a["headers"])

    # Put exact times on the movements so the calculations are predictable.
    t0 = datetime(2026, 1, 5, 8, 0, tzinfo=UTC)
    times = {
        m1["id"]: (t0, t0 + timedelta(hours=1)),  # 1h to acknowledge
        m2["id"]: (t0 + timedelta(hours=3), t0 + timedelta(hours=3, minutes=30)),  # B held 2h30m
        m3["id"]: (t0 + timedelta(days=1), None),
    }
    for mid, (moved, acked) in times.items():
        db.execute(update(Movement).where(Movement.id == uuid.UUID(mid)).values(moved_at=moved, acknowledged_at=acked))
    db.commit()

    history = client.get(f"{DOCS}/{doc['id']}/movements", headers=a["headers"]).json()
    assert [h["id"] for h in history] == [m1["id"], m2["id"], m3["id"]]  # oldest first
    first, second, third = history
    assert (first["from_user_name"], first["to_user_name"], first["moved_by_name"]) == (
        "Staff Person",
        "Staff Person",
        "Staff Person",
    )
    assert first["to_department_name"] == "Finance" and first["remarks"] == "first"
    assert first["time_to_acknowledge_seconds"] == 3600 and first["time_to_acknowledge"] == "1h 0m"
    assert first["time_held_seconds"] == 2 * 3600 + 30 * 60 and first["time_held"] == "2h 30m"
    assert first["is_current_holding"] is False
    assert second["time_to_acknowledge_seconds"] == 1800
    assert second["is_current_holding"] is True and second["time_held_seconds"] > 0  # C still holds it
    assert third["status"] == "rejected" and third["time_held"] is None and third["time_to_acknowledge"] is None

    # The document detail includes the same history
    detail = _doc(client, a["headers"], doc["id"])
    assert [m["id"] for m in detail["movements"]] == [m1["id"], m2["id"], m3["id"]]


def test_humanize():
    assert humanize(None) is None
    assert humanize(45) == "45s"
    assert humanize(3725) == "1h 2m"
    assert humanize(2 * 86400 + 7 * 3600 + 33 * 60) == "2d 7h 33m"
