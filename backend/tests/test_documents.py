"""Documents: create, view, edit, delete, permissions, search/filters/sorting/pagination, overdue, audit."""

import uuid
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select, update

from app.models.audit_log import AuditLog
from app.models.document import Document
from tests.factories import (
    DOCS,
    add_user,
    change_status,
    create_department,
    create_document,
    me,
    set_department,
    signup,
)

YESTERDAY = (date.today() - timedelta(days=1)).isoformat()
TOMORROW = (date.today() + timedelta(days=1)).isoformat()


def _list(client, headers, **params) -> dict:
    r = client.get(DOCS, params=params, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


def _titles(client, headers, **params) -> list[str]:
    return [d["title"] for d in _list(client, headers, **params)["items"]]


# ---------- create / read / edit / delete ----------


def test_create_sets_holder_department_and_status(client):
    owner = signup(client)
    staff = add_user(client, owner["headers"], "staff")
    dept = create_department(client, owner["headers"])
    set_department(client, owner["headers"], staff["id"], dept["id"])

    doc = create_document(client, staff["headers"], "Transcript request", priority="high", document_type="letter")
    assert doc["status"] == "received"
    assert doc["created_by"] == doc["current_holder_id"] == staff["id"]
    assert doc["current_department_id"] == dept["id"]  # creator's department by default
    assert doc["priority"] == "high" and doc["is_overdue"] is False

    other = create_department(client, owner["headers"])
    doc2 = create_document(client, staff["headers"], department_id=other["id"])
    assert doc2["current_department_id"] == other["id"]


def test_create_rejects_department_of_another_org(client):
    owner = signup(client)
    foreign = create_department(client, signup(client)["headers"])
    r = client.post(DOCS, json={"title": "X doc", "department_id": foreign["id"]}, headers=owner["headers"])
    assert r.status_code == 404


def test_viewer_cannot_create(client):
    owner = signup(client)
    viewer = add_user(client, owner["headers"], "viewer")
    assert client.post(DOCS, json={"title": "Nope"}, headers=viewer["headers"]).status_code == 403


def test_get_by_id_and_by_tracking_number(client):
    owner = signup(client, prefix="KIDO")
    doc = create_document(client, owner["headers"])
    assert client.get(f"{DOCS}/{doc['id']}", headers=owner["headers"]).json()["id"] == doc["id"]
    r = client.get(f"{DOCS}/by-tracking/{doc['tracking_number'].lower()}", headers=owner["headers"])
    assert r.status_code == 200 and r.json()["id"] == doc["id"]
    assert client.get(f"{DOCS}/by-tracking/KIDO-1999-0001", headers=owner["headers"]).status_code == 404
    assert client.get(f"{DOCS}/{uuid.uuid4()}", headers=owner["headers"]).status_code == 404


def test_edit_rules(client):
    owner = signup(client)
    creator = add_user(client, owner["headers"], "staff")
    stranger = add_user(client, owner["headers"], "staff")
    doc = create_document(client, creator["headers"])
    url = f"{DOCS}/{doc['id']}"

    changes = {"title": "New title", "priority": "urgent", "due_date": TOMORROW}
    r = client.patch(url, json=changes, headers=creator["headers"])
    assert r.status_code == 200
    assert (r.json()["title"], r.json()["priority"], r.json()["due_date"]) == ("New title", "urgent", TOMORROW)
    assert client.patch(url, json={"title": "Hack"}, headers=stranger["headers"]).status_code == 403
    assert client.patch(url, json={"description": "By owner"}, headers=owner["headers"]).status_code == 200


def test_delete_is_admin_only_and_soft(client, db):
    owner = signup(client)
    staff = add_user(client, owner["headers"], "staff")
    doc = create_document(client, staff["headers"])
    assert client.delete(f"{DOCS}/{doc['id']}", headers=staff["headers"]).status_code == 403
    assert client.delete(f"{DOCS}/{doc['id']}", headers=owner["headers"]).status_code == 204
    assert client.get(f"{DOCS}/{doc['id']}", headers=owner["headers"]).status_code == 404
    assert _list(client, owner["headers"])["total"] == 0
    row = db.get(Document, uuid.UUID(doc["id"]))
    assert row is not None and row.deleted_at is not None  # still in the database


# ---------- list: search, filters, sorting, pagination ----------


def test_search_is_case_insensitive_over_title_number_and_description(client):
    owner = signup(client, prefix="SRCH")
    h = owner["headers"]
    create_document(client, h, "Admission letter")
    b = create_document(client, h, "Fees", description="School FEES for semester two")
    create_document(client, h, "Other")
    assert _titles(client, h, q="ADMISSION") == ["Admission letter"]
    assert _titles(client, h, q="semester") == ["Fees"]
    assert _titles(client, h, q=b["tracking_number"].lower()) == ["Fees"]
    assert _titles(client, h, q="100%") == []  # % is searched literally, not as a wildcard


def test_filters(client):
    owner = signup(client)
    h = owner["headers"]
    staff = add_user(client, h, "staff")
    dept = create_department(client, h)
    create_document(client, h, "Doc A", priority="urgent", document_type="memo", department_id=dept["id"])
    create_document(client, staff["headers"], "Doc B", priority="low", document_type="Letter")
    c = create_document(client, h, "Doc C")
    change_status(client, h, c["id"], "in_review")

    assert _titles(client, h, status="in_review") == ["Doc C"]
    assert _titles(client, h, priority="urgent") == ["Doc A"]
    assert _titles(client, h, department_id=dept["id"]) == ["Doc A"]
    assert _titles(client, h, holder_id=staff["id"]) == ["Doc B"]
    assert _titles(client, h, document_type="letter") == ["Doc B"]
    today = date.today().isoformat()
    assert _list(client, h, created_from=today, created_to=today)["total"] == 3
    assert _list(client, h, created_to=(date.today() - timedelta(days=1)).isoformat())["total"] == 0
    assert client.get(DOCS, params={"status": "bogus"}, headers=h).status_code == 422


def test_created_date_filters(client, db):
    owner = signup(client)
    h = owner["headers"]
    old = create_document(client, h, "Old")
    create_document(client, h, "New")
    db.execute(
        update(Document)
        .where(Document.id == uuid.UUID(old["id"]))
        .values(created_at=datetime(2025, 3, 10, 12, tzinfo=UTC))
    )
    db.commit()
    assert _titles(client, h, created_from="2025-03-10", created_to="2025-03-10") == ["Old"]
    assert _titles(client, h, created_from="2025-03-11") == ["New"]


def test_sorting(client):
    owner = signup(client)
    h = owner["headers"]
    create_document(client, h, "first", priority="low", due_date="2030-01-03")
    create_document(client, h, "second", priority="urgent", due_date="2030-01-01")
    create_document(client, h, "third", priority="normal")  # no due date
    create_document(client, h, "fourth", priority="high", due_date="2030-01-02")

    assert _titles(client, h) == ["fourth", "third", "second", "first"]  # newest first by default
    assert _titles(client, h, sort="created_at") == ["first", "second", "third", "fourth"]
    assert _titles(client, h, sort="-priority") == ["second", "fourth", "third", "first"]
    assert _titles(client, h, sort="priority") == ["first", "third", "fourth", "second"]
    assert _titles(client, h, sort="due_date") == ["second", "fourth", "first", "third"]  # no date last
    assert _titles(client, h, sort="-due_date") == ["first", "fourth", "second", "third"]
    assert client.get(DOCS, params={"sort": "title"}, headers=h).status_code == 422


def test_pagination(client):
    owner = signup(client)
    h = owner["headers"]
    for i in range(5):
        create_document(client, h, f"Doc {i}")
    page1 = _list(client, h, page=1, size=2)
    page3 = _list(client, h, page=3, size=2)
    assert (page1["total"], page1["page"], page1["size"], len(page1["items"])) == (5, 1, 2, 2)
    assert len(page3["items"]) == 1
    all_ids = {d["id"] for p in (1, 2, 3) for d in _list(client, h, page=p, size=2)["items"]}
    assert len(all_ids) == 5


def test_overdue(client):
    owner = signup(client)
    h = owner["headers"]
    late = create_document(client, h, "late", due_date=YESTERDAY)
    create_document(client, h, "on time", due_date=TOMORROW)
    create_document(client, h, "no date")
    done = create_document(client, h, "late but done", due_date=YESTERDAY)
    for s in ("in_review", "approved"):
        change_status(client, h, done["id"], s)

    assert late["is_overdue"] is True
    assert _titles(client, h, overdue="true") == ["late"]
    assert set(_titles(client, h, overdue="false")) == {"on time", "no date", "late but done"}
    got = client.get(f"{DOCS}/{done['id']}", headers=h).json()
    assert got["is_overdue"] is False  # approved documents are never overdue


# ---------- audit ----------


def test_document_actions_are_audited(client, db):
    owner = signup(client)
    h = owner["headers"]
    doc = create_document(client, h)
    client.patch(f"{DOCS}/{doc['id']}", json={"priority": "urgent"}, headers=h)
    change_status(client, h, doc["id"], "in_review", remarks="Checking signatures")
    client.delete(f"{DOCS}/{doc['id']}", headers=h)

    rows = db.scalars(
        select(AuditLog).where(AuditLog.entity_id == uuid.UUID(doc["id"])).order_by(AuditLog.created_at)
    ).all()
    assert [r.action for r in rows] == [
        "document.created",
        "document.updated",
        "document.status_changed",
        "document.deleted",
    ]
    status_row = rows[2]
    assert status_row.details["from"] == "received" and status_row.details["to"] == "in_review"
    assert status_row.details["remarks"] == "Checking signatures"
    assert rows[1].details["before"] == {"priority": "normal"} and rows[1].details["after"] == {"priority": "urgent"}
    assert all(r.entity_type == "document" and str(r.user_id) == me(client, h)["id"] for r in rows)
    assert all(r.details["tracking_number"] == doc["tracking_number"] for r in rows)
