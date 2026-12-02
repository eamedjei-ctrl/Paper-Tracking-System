"""TENANT ISOLATION for departments and documents: Organization A can never see or touch
Organization B's records. Every attempt must look like "doesn't exist" (404)."""

import uuid

from tests.factories import (
    DEPTS,
    DOCS,
    add_user,
    change_status,
    create_department,
    create_document,
    me,
    signup,
    transfer,
)


def _setup(client):
    a = signup(client, org_name="Org A", prefix="ORGA")
    b = signup(client, org_name="Org B", prefix="ORGB")
    b_dept = create_department(client, b["headers"], "B Registry")
    b_doc = create_document(client, b["headers"], "B's private letter", department_id=b_dept["id"])
    return a, b, b_dept, b_doc


def test_org_a_cannot_see_org_b_documents(client):
    a, _, _, b_doc = _setup(client)
    ah = a["headers"]
    assert client.get(DOCS, headers=ah).json()["total"] == 0
    assert client.get(DOCS, params={"q": "private"}, headers=ah).json()["total"] == 0
    assert client.get(f"{DOCS}/{b_doc['id']}", headers=ah).status_code == 404
    assert client.get(f"{DOCS}/by-tracking/{b_doc['tracking_number']}", headers=ah).status_code == 404


def test_org_a_cannot_edit_change_status_or_delete_org_b_documents(client):
    a, b, _, b_doc = _setup(client)
    ah = a["headers"]
    assert client.patch(f"{DOCS}/{b_doc['id']}", json={"title": "Hijacked"}, headers=ah).status_code == 404
    assert change_status(client, ah, b_doc["id"], "in_review").status_code == 404
    assert client.delete(f"{DOCS}/{b_doc['id']}", headers=ah).status_code == 404
    still = client.get(f"{DOCS}/{b_doc['id']}", headers=b["headers"]).json()
    assert still["title"] == "B's private letter" and still["status"] == "received"


def test_org_a_cannot_see_or_change_org_b_departments(client):
    a, b, b_dept, _ = _setup(client)
    ah = a["headers"]
    assert client.get(DEPTS, headers=ah).json()["total"] == 0
    assert client.get(f"{DEPTS}/{b_dept['id']}", headers=ah).status_code == 404
    assert client.patch(f"{DEPTS}/{b_dept['id']}", json={"name": "Hijacked"}, headers=ah).status_code == 404
    assert client.delete(f"{DEPTS}/{b_dept['id']}", headers=ah).status_code == 404
    assert client.get(f"{DEPTS}/{b_dept['id']}", headers=b["headers"]).json()["name"] == "B Registry"


def test_org_a_cannot_file_a_document_into_org_b_department(client):
    a, _, b_dept, _ = _setup(client)
    r = client.post(DOCS, json={"title": "Sneaky", "department_id": b_dept["id"]}, headers=a["headers"])
    assert r.status_code == 404


def test_other_orgs_document_looks_exactly_like_a_missing_one(client):
    a, _, _, b_doc = _setup(client)
    other = client.get(f"{DOCS}/{b_doc['id']}", headers=a["headers"])
    missing = client.get(f"{DOCS}/{uuid.uuid4()}", headers=a["headers"])
    assert other.status_code == missing.status_code == 404
    assert other.json() == missing.json()


# ---------- Phase 4: transfers, movements, audit ----------

MOVES = "/api/v1/movements"


def test_cannot_transfer_to_another_orgs_user(client):
    a, b, _, _ = _setup(client)
    a_doc = create_document(client, a["headers"])
    r = transfer(client, a["headers"], a_doc["id"], me(client, b["headers"])["id"])
    assert r.status_code == 404


def test_cannot_see_or_act_on_another_orgs_movements(client):
    a, b, _, b_doc = _setup(client)
    b_staff = add_user(client, b["headers"], "staff")
    mv = transfer(client, b["headers"], b_doc["id"], b_staff["id"]).json()
    ah = a["headers"]
    assert client.get(f"{MOVES}/{mv['id']}", headers=ah).status_code == 404
    assert client.post(f"{MOVES}/{mv['id']}/acknowledge", headers=ah).status_code == 404
    assert client.post(f"{MOVES}/{mv['id']}/reject", json={"reason": "nope"}, headers=ah).status_code == 404
    assert client.post(f"{MOVES}/{mv['id']}/cancel", headers=ah).status_code == 404
    assert client.get(f"{DOCS}/{b_doc['id']}/movements", headers=ah).status_code == 404
    assert client.get(f"{DOCS}/{b_doc['id']}/audit", headers=ah).status_code == 404
    assert (
        client.post(f"{DOCS}/{b_doc['id']}/transfer", json={"to_user_id": b_staff["id"]}, headers=ah).status_code == 404
    )
    assert client.get(f"{MOVES}/pending", headers=ah).json()["total"] == 0
    assert client.get(f"{MOVES}/sent", headers=ah).json()["total"] == 0
    # B's transfer is untouched
    assert client.get(f"{MOVES}/{mv['id']}", headers=b["headers"]).json()["status"] == "pending"


def test_audit_log_is_per_organization(client):
    a, b, _, b_doc = _setup(client)
    entries = client.get("/api/v1/audit-logs", params={"size": 100}, headers=a["headers"]).json()["items"]
    assert entries and all(e["entity_id"] != b_doc["id"] for e in entries)
    assert (
        client.get("/api/v1/audit-logs", params={"entity_id": b_doc["id"]}, headers=a["headers"]).json()["total"] == 0
    )
