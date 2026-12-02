"""Phase 5: advanced search, pending-transfer guard, and the users directory."""

from datetime import date, timedelta

from tests.factories import (
    DOCS,
    MOVES,
    add_user,
    change_status,
    create_department,
    create_document,
    me,
    set_department,
    signup,
    transfer,
)


def _titles(client, headers, **params) -> set[str]:
    r = client.get(DOCS, params=params, headers=headers)
    assert r.status_code == 200, r.text
    return {d["title"] for d in r.json()["items"]}


# ---------- pending transfer guard ----------


def test_cannot_archive_or_delete_with_pending_transfer(client):
    owner = signup(client)
    h = owner["headers"]
    staff = add_user(client, h, "staff")
    doc = create_document(client, h)
    for s in ("in_review", "approved"):
        change_status(client, h, doc["id"], s)
    mv = transfer(client, h, doc["id"], staff["id"]).json()

    r = change_status(client, h, doc["id"], "archived")
    assert r.status_code == 409 and r.json()["error"]["code"] == "transfer_pending"
    assert "Cancel the pending transfer first" in r.json()["error"]["message"]
    r = client.delete(f"{DOCS}/{doc['id']}", headers=h)
    assert r.status_code == 409 and r.json()["error"]["code"] == "transfer_pending"

    client.post(f"{MOVES}/{mv['id']}/cancel", headers=h)
    assert change_status(client, h, doc["id"], "archived").status_code == 200
    assert client.delete(f"{DOCS}/{doc['id']}", headers=h).status_code == 204


# ---------- advanced search ----------


def test_search_includes_remarks(client):
    owner = signup(client)
    h = owner["headers"]
    staff = add_user(client, h, "staff")
    a = create_document(client, h, "Plain one")
    b = create_document(client, h, "Plain two")
    create_document(client, h, "Plain three")
    transfer(client, h, a["id"], staff["id"], remarks="Needs the BURSAR signature")
    change_status(client, h, b["id"], "in_review", remarks="waiting for headmaster")
    assert _titles(client, h, q="bursar") == {"Plain one"}
    assert _titles(client, h, q="Headmaster") == {"Plain two"}


def test_multiple_values_and_new_filters(client):
    owner = signup(client)
    h = owner["headers"]
    staff = add_user(client, h, "staff")
    dept = create_department(client, h, "Registry")
    set_department(client, h, me(client, h)["id"], dept["id"])
    soon = (date.today() + timedelta(days=3)).isoformat()
    later = (date.today() + timedelta(days=30)).isoformat()

    d1 = create_document(client, h, "Mine urgent", priority="urgent", due_date=soon)
    create_document(client, h, "Mine low", priority="low", is_confidential=True, due_date=later)
    d3 = create_document(client, staff["headers"], "Staff high", priority="high")
    change_status(client, h, d1["id"], "in_review")
    transfer(client, staff["headers"], d3["id"], me(client, h)["id"])

    assert _titles(client, h, priority=["urgent", "high"]) == {"Mine urgent", "Staff high"}
    assert _titles(client, h, status=["received", "in_review"]) == {"Mine urgent", "Mine low", "Staff high"}
    assert _titles(client, h, created_by=staff["id"]) == {"Staff high"}
    assert _titles(client, h, is_confidential="true") == {"Mine low"}
    assert _titles(client, h, pending_transfer="true") == {"Staff high"}
    assert _titles(client, h, pending_transfer="false") == {"Mine urgent", "Mine low"}
    assert _titles(client, h, held_by_me="true") == {"Mine urgent", "Mine low"}
    assert _titles(client, h, held_by_me="false") == {"Staff high"}
    assert _titles(client, h, my_department="true") == {"Mine urgent", "Mine low"}
    assert _titles(client, h, due_from=date.today().isoformat(), due_to=soon) == {"Mine urgent"}
    assert _titles(client, h, due_from=soon) == {"Mine urgent", "Mine low"}
    # my_department for someone with no department -> nothing
    assert _titles(client, staff["headers"], my_department="true") == set()


# ---------- users directory ----------


def test_directory_for_everyone_without_personal_details(client):
    owner = signup(client)
    h = owner["headers"]
    dept = create_department(client, h, "Finance")
    staff = add_user(client, h, "staff")
    viewer = add_user(client, h, "viewer")
    gone = add_user(client, h, "staff")
    set_department(client, h, staff["id"], dept["id"])
    client.patch(f"/api/v1/users/{gone['id']}", json={"is_active": False}, headers=h)
    signup(client)  # another organization

    for who in (staff, viewer):
        r = client.get("/api/v1/users/directory", headers=who["headers"])
        assert r.status_code == 200
        body = r.json()
        ids = {u["id"] for u in body["items"]}
        assert ids == {me(client, h)["id"], staff["id"], viewer["id"]}  # no deactivated, no other org
        assert set(body["items"][0]) == {"id", "full_name", "role", "department_id", "department_name"}
        assert "@" not in r.text  # no email anywhere

    entry = next(u for u in client.get("/api/v1/users/directory", headers=h).json()["items"] if u["id"] == staff["id"])
    assert entry["department_name"] == "Finance"
    r = client.get("/api/v1/users/directory", params={"department_id": dept["id"]}, headers=h).json()
    assert [u["id"] for u in r["items"]] == [staff["id"]]
    r = client.get("/api/v1/users/directory", params={"q": "viewer"}, headers=h).json()
    assert [u["id"] for u in r["items"]] == [viewer["id"]]
