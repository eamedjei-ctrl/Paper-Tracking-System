"""TENANT ISOLATION for departments and documents: Organization A can never see or touch
Organization B's records. Every attempt must look like "doesn't exist" (404)."""

import uuid

from tests.factories import DEPTS, DOCS, change_status, create_department, create_document, signup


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
