"""Departments: CRUD, who may do what, unique names, the department head, and delete protection."""

import uuid

from sqlalchemy import select

from app.models.audit_log import AuditLog
from tests.factories import DEPTS, add_user, create_department, create_document, me, signup


def test_admin_creates_and_everyone_can_list_and_view(client):
    owner = signup(client)
    viewer = add_user(client, owner["headers"], "viewer")
    dept = create_department(client, owner["headers"], "Registry", code="REG", location="Block A")
    assert dept["code"] == "REG" and dept["location"] == "Block A"

    listing = client.get(DEPTS, headers=viewer["headers"]).json()
    assert listing["total"] == 1 and listing["items"][0]["name"] == "Registry"
    assert set(listing) == {"items", "total", "page", "size"}
    assert client.get(f"{DEPTS}/{dept['id']}", headers=viewer["headers"]).status_code == 200


def test_staff_and_viewers_cannot_create_edit_or_delete(client):
    owner = signup(client)
    dept = create_department(client, owner["headers"])
    for role in ("staff", "viewer"):
        h = add_user(client, owner["headers"], role)["headers"]
        assert client.post(DEPTS, json={"name": "Nope"}, headers=h).status_code == 403
        assert client.patch(f"{DEPTS}/{dept['id']}", json={"name": "Nope"}, headers=h).status_code == 403
        assert client.delete(f"{DEPTS}/{dept['id']}", headers=h).status_code == 403


def test_names_are_unique_ignoring_case(client):
    owner = signup(client)
    create_department(client, owner["headers"], "Finance")
    r = client.post(DEPTS, json={"name": "  FINANCE "}, headers=owner["headers"])
    assert r.status_code == 409 and r.json()["error"]["code"] == "department_name_taken"
    # Renaming another department to the same name is also refused
    other = create_department(client, owner["headers"], "Accounts")
    assert client.patch(f"{DEPTS}/{other['id']}", json={"name": "finance"}, headers=owner["headers"]).status_code == 409
    # ...but the same name is fine in ANOTHER organization
    create_department(client, signup(client)["headers"], "Finance")


def test_name_can_be_reused_after_delete(client):
    owner = signup(client)
    dept = create_department(client, owner["headers"], "Finance")
    assert client.delete(f"{DEPTS}/{dept['id']}", headers=owner["headers"]).status_code == 204
    assert client.get(f"{DEPTS}/{dept['id']}", headers=owner["headers"]).status_code == 404
    create_department(client, owner["headers"], "Finance")


def test_update_department(client):
    owner = signup(client)
    dept = create_department(client, owner["headers"], "Finance")
    r = client.patch(f"{DEPTS}/{dept['id']}", json={"location": "Room 9", "name": "finance"}, headers=owner["headers"])
    assert r.status_code == 200 and r.json()["location"] == "Room 9" and r.json()["name"] == "finance"


def test_head_must_belong_to_the_same_organization(client):
    owner = signup(client)
    staff = add_user(client, owner["headers"], "staff")
    other_org_user = me(client, signup(client)["headers"])
    ok = create_department(client, owner["headers"], head_user_id=staff["id"])
    assert ok["head_user_id"] == staff["id"]
    for bad in (other_org_user["id"], str(uuid.uuid4())):
        r = client.post(DEPTS, json={"name": "Bad head", "head_user_id": bad}, headers=owner["headers"])
        assert r.status_code == 404
        r = client.patch(f"{DEPTS}/{ok['id']}", json={"head_user_id": bad}, headers=owner["headers"])
        assert r.status_code == 404
    # null removes the head
    r = client.patch(f"{DEPTS}/{ok['id']}", json={"head_user_id": None}, headers=owner["headers"])
    assert r.json()["head_user_id"] is None


def test_cannot_delete_department_holding_active_documents(client):
    owner = signup(client)
    dept = create_department(client, owner["headers"])
    doc = create_document(client, owner["headers"], department_id=dept["id"])
    r = client.delete(f"{DEPTS}/{dept['id']}", headers=owner["headers"])
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "department_has_documents"
    assert r.json()["error"]["details"] == {"active_documents": 1}
    # Once the document is archived, the department can go
    for s in ("in_review", "approved", "archived"):
        client.patch(f"/api/v1/documents/{doc['id']}/status", json={"status": s}, headers=owner["headers"])
    assert client.delete(f"{DEPTS}/{dept['id']}", headers=owner["headers"]).status_code == 204


def test_user_and_invitation_department_must_be_in_the_org(client):
    owner = signup(client)
    staff = add_user(client, owner["headers"], "staff")
    foreign = create_department(client, signup(client)["headers"])
    r = client.patch(f"/api/v1/users/{staff['id']}", json={"department_id": foreign["id"]}, headers=owner["headers"])
    assert r.status_code == 404
    r = client.post(
        "/api/v1/invitations", json={"email": "x@example.com", "department_id": foreign["id"]}, headers=owner["headers"]
    )
    assert r.status_code == 404


def test_department_changes_are_audited(client, db):
    owner = signup(client)
    dept = create_department(client, owner["headers"], "Finance")
    client.patch(f"{DEPTS}/{dept['id']}", json={"code": "FIN"}, headers=owner["headers"])
    client.delete(f"{DEPTS}/{dept['id']}", headers=owner["headers"])
    stmt = select(AuditLog).where(AuditLog.entity_id == uuid.UUID(dept["id"])).order_by(AuditLog.created_at)
    rows = db.scalars(stmt).all()
    assert [r.action for r in rows] == ["department.created", "department.updated", "department.deleted"]
    assert rows[1].details == {"before": {"code": None}, "after": {"code": "FIN"}}
    assert all(str(r.user_id) == me(client, owner["headers"])["id"] for r in rows)
