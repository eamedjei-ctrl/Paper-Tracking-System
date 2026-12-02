"""The audit log: every action is recorded (with IP and browser), and nothing can change it."""

import uuid

import pytest
from sqlalchemy import select

from app.models.audit_log import AuditLog, AuditLogIsReadOnly
from tests.factories import (
    DOCS,
    MOVES,
    PASSWORD,
    add_user,
    change_status,
    create_document,
    invite,
    me,
    signup,
    transfer,
)

AUDIT = "/api/v1/audit-logs"


def _actions(client, headers, **params) -> list[str]:
    r = client.get(AUDIT, params={"size": 100, **params}, headers=headers)
    assert r.status_code == 200, r.text
    return [e["action"] for e in r.json()["items"]]


def test_everything_is_recorded(client):
    owner = signup(client)
    h = owner["headers"]
    client.post("/api/v1/auth/login", json={"email": owner["email"], "password": PASSWORD})
    client.post("/api/v1/auth/login", json={"email": owner["email"], "password": "wrong-password"})
    inv = invite(client, h)
    client.delete(f"/api/v1/invitations/{inv['id']}", headers=h)
    staff = add_user(client, h, "staff")  # invitation.created + invitation.accepted
    client.patch(f"/api/v1/users/{staff['id']}", json={"role": "admin"}, headers=h)
    doc = create_document(client, h)
    change_status(client, h, doc["id"], "in_review", remarks="looking")
    mv = transfer(client, h, doc["id"], staff["id"]).json()
    client.post(f"{MOVES}/{mv['id']}/cancel", headers=h)
    mv = transfer(client, h, doc["id"], staff["id"]).json()
    client.post(f"{MOVES}/{mv['id']}/reject", json={"reason": "not now"}, headers=staff["headers"])
    mv = transfer(client, h, doc["id"], staff["id"]).json()
    client.post(f"{MOVES}/{mv['id']}/acknowledge", headers=staff["headers"])

    recorded = set(_actions(client, h))
    assert {
        "user.signup",
        "user.login",
        "user.login_failed",
        "invitation.created",
        "invitation.revoked",
        "invitation.accepted",
        "user.role_changed",
        "document.created",
        "document.status_changed",
        "movement.transferred",
        "movement.cancelled",
        "movement.rejected",
        "movement.acknowledged",
    } <= recorded

    role = client.get(AUDIT, params={"action": "user.role_changed"}, headers=h).json()["items"][0]
    assert role["details"] == {"from": "staff", "to": "admin"} and role["entity_id"] == staff["id"]


def test_ip_address_and_user_agent_are_captured(client):
    owner = signup(client)
    r = client.post(DOCS, json={"title": "From my phone"}, headers={**owner["headers"], "User-Agent": "PaperApp/1.0"})
    assert r.status_code == 201
    entry = client.get(AUDIT, params={"action": "document.created"}, headers=owner["headers"]).json()["items"][0]
    assert entry["user_agent"] == "PaperApp/1.0"
    assert entry["ip_address"] == "testclient"  # the test client's "address"
    assert entry["user_name"] == me(client, owner["headers"])["full_name"]


def test_filters_and_pagination(client):
    owner = signup(client)
    h = owner["headers"]
    staff = add_user(client, h, "staff")
    doc = create_document(client, h)
    create_document(client, staff["headers"])
    assert _actions(client, h, entity_type="document", user_id=staff["id"]) == ["document.created"]
    assert _actions(client, h, entity_id=doc["id"]) == ["document.created"]
    assert _actions(client, h, date_from="2000-01-01", date_to="2000-12-31") == []
    page = client.get(AUDIT, params={"size": 2, "page": 1}, headers=h).json()
    assert len(page["items"]) == 2 and page["total"] > 2


def test_only_admins_can_read_the_full_log(client):
    owner = signup(client)
    for role in ("staff", "viewer"):
        assert client.get(AUDIT, headers=add_user(client, owner["headers"], role)["headers"]).status_code == 403
    assert client.get(AUDIT, headers=add_user(client, owner["headers"], "admin")["headers"]).status_code == 200


def test_audit_log_cannot_be_changed_through_the_api(client):
    owner = signup(client)
    h = owner["headers"]
    entry_id = client.get(AUDIT, headers=h).json()["items"][0]["id"]
    assert client.delete(AUDIT, headers=h).status_code == 405
    assert client.post(AUDIT, json={}, headers=h).status_code == 405
    url = f"{AUDIT}/{entry_id}"
    assert client.delete(url, headers=h).status_code in (404, 405)
    assert client.patch(url, json={"action": "x"}, headers=h).status_code in (404, 405)
    assert client.put(url, json={"action": "x"}, headers=h).status_code in (404, 405)


def test_audit_log_cannot_be_changed_in_code_either(client, db):
    signup(client)
    entry = db.scalars(select(AuditLog)).first()
    entry.action = "tampered"
    with pytest.raises(AuditLogIsReadOnly):
        db.commit()
    db.rollback()
    db.delete(db.scalars(select(AuditLog)).first())
    with pytest.raises(AuditLogIsReadOnly):
        db.commit()


def test_document_audit_trail(client):
    owner = signup(client)
    h = owner["headers"]
    staff = add_user(client, h, "staff")
    outsider = add_user(client, h, "staff")
    doc = create_document(client, staff["headers"], "Secret", is_confidential=True)
    create_document(client, staff["headers"], "Unrelated")
    change_status(client, staff["headers"], doc["id"], "in_review")
    mv = transfer(client, staff["headers"], doc["id"], me(client, h)["id"]).json()
    client.post(f"{MOVES}/{mv['id']}/acknowledge", headers=h)

    r = client.get(f"{DOCS}/{doc['id']}/audit", headers=staff["headers"])  # creator may see it
    assert r.status_code == 200
    assert [e["action"] for e in r.json()["items"]] == [
        "document.created",
        "document.status_changed",
        "movement.transferred",
        "movement.acknowledged",
    ]
    # Someone who can't see the (confidential) document can't see its history either
    assert client.get(f"{DOCS}/{doc['id']}/audit", headers=outsider["headers"]).status_code == 404
    assert client.get(f"{DOCS}/{uuid.uuid4()}/audit", headers=h).status_code == 404
