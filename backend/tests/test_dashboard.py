"""Dashboard numbers on known data, department scoping for staff, and tenant isolation."""

import uuid
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import update

from app.models.audit_log import AuditLog
from app.models.document import Document
from app.models.movement import Movement
from tests.factories import (
    MOVES,
    add_user,
    change_status,
    create_department,
    create_document,
    set_department,
    signup,
    transfer,
)

DASH = "/api/v1/dashboard"
YESTERDAY = (date.today() - timedelta(days=1)).isoformat()


def _world(client, db):
    """Org with Registry (staff R) and Finance (staff F):
    - Registry: doc1 received+overdue, doc2 approved (took 2h), doc3 in_review + pending transfer to F
    - Finance:  doc4 acknowledged transfer from R (took 30 min to acknowledge)
    """
    owner = signup(client)
    h = owner["headers"]
    reg = create_department(client, h, "Registry")
    fin = create_department(client, h, "Finance")
    r = add_user(client, h, "staff")
    f = add_user(client, h, "staff")
    set_department(client, h, r["id"], reg["id"])
    set_department(client, h, f["id"], fin["id"])

    d1 = create_document(client, r["headers"], "Doc one", due_date=YESTERDAY)
    d2 = create_document(client, r["headers"], "Doc two")
    for s in ("in_review", "approved"):
        change_status(client, r["headers"], d2["id"], s)
    d3 = create_document(client, r["headers"], "Doc three")
    change_status(client, r["headers"], d3["id"], "in_review")
    transfer(client, r["headers"], d3["id"], f["id"])
    d4 = create_document(client, r["headers"], "Doc four")
    mv = transfer(client, r["headers"], d4["id"], f["id"]).json()
    client.post(f"{MOVES}/{mv['id']}/acknowledge", headers=f["headers"])

    # Exact times for the averages: doc2 created 2h before approval; doc4 acknowledged 30 min after sending
    approved_at = db.query(AuditLog).filter(AuditLog.action == "document.status_changed").all()
    approved = next(a for a in approved_at if a.details.get("to") == "approved")
    db.execute(
        update(Document)
        .where(Document.id == uuid.UUID(d2["id"]))
        .values(created_at=approved.created_at - timedelta(hours=2))
    )
    m = db.get(Movement, uuid.UUID(mv["id"]))
    db.execute(update(Movement).where(Movement.id == m.id).values(moved_at=m.acknowledged_at - timedelta(minutes=30)))
    db.commit()
    return {"owner": owner, "reg": reg, "fin": fin, "r": r, "f": f, "docs": (d1, d2, d3, d4)}


def test_summary_for_admin(client, db):
    w = _world(client, db)
    s = client.get(f"{DASH}/summary", headers=w["owner"]["headers"]).json()
    assert s["total"] == 4
    assert s["by_status"] == {"received": 2, "in_review": 1, "approved": 1, "rejected": 0, "archived": 0}
    assert s["overdue"] == 1 and s["pending_acknowledgements"] == 1
    assert s["created_this_month"] == 4 and s["created_this_week"] >= 3  # doc2's date was moved back 2h


def test_by_department(client, db):
    w = _world(client, db)
    rows = {r["department_name"]: r for r in client.get(f"{DASH}/by-department", headers=w["owner"]["headers"]).json()}
    reg, fin = rows["Registry"], rows["Finance"]
    assert (reg["held"], reg["overdue"]) == (3, 1)  # doc1, doc2 (approved still held), doc3
    assert (fin["held"], fin["overdue"]) == (1, 0)  # doc4
    assert abs(reg["avg_processing_seconds"] - 7200) <= 2 and reg["avg_processing"].startswith("2h")
    assert fin["avg_processing_seconds"] is None
    assert abs(fin["avg_time_to_acknowledge_seconds"] - 1800) <= 2 and fin["avg_time_to_acknowledge"] == "30m"


def test_trends(client, db):
    w = _world(client, db)
    t = client.get(f"{DASH}/trends", params={"period": "7d"}, headers=w["owner"]["headers"]).json()
    assert t["period_days"] == 7 and len(t["days"]) == 7
    assert t["days"][-1]["date"] == datetime.now(UTC).date().isoformat()
    assert t["total_created"] == 4 and t["total_completed"] == 1
    assert client.get(f"{DASH}/trends", params={"period": "999d"}, headers=w["owner"]["headers"]).status_code == 400
    assert client.get(f"{DASH}/trends", params={"period": "month"}, headers=w["owner"]["headers"]).status_code == 422


def test_bottlenecks(client, db):
    w = _world(client, db)
    b = client.get(f"{DASH}/bottlenecks", headers=w["owner"]["headers"]).json()
    titles = [d["title"] for d in b["longest_held"]]
    assert set(titles) == {"Doc one", "Doc three", "Doc four"}  # approved doc2 isn't active
    assert titles[0] == "Doc one"  # held longest (created first, never moved)
    first = b["longest_held"][0]
    assert first["holder_name"] == "Staff Person" and first["department_name"] == "Registry" and first["is_overdue"]
    assert b["slowest_acknowledging_departments"][0]["department_name"] == "Finance"


def test_my(client, db):
    w = _world(client, db)
    r_my = client.get(f"{DASH}/my", headers=w["r"]["headers"]).json()
    assert (r_my["holding"], r_my["pending_for_me"], r_my["my_overdue"]) == (3, 0, 1)
    f_my = client.get(f"{DASH}/my", headers=w["f"]["headers"]).json()
    assert (f_my["holding"], f_my["pending_for_me"]) == (1, 1)
    assert f_my["pending_items"][0]["title"] == "Doc three"


def test_staff_see_only_their_department(client, db):
    w = _world(client, db)
    s = client.get(f"{DASH}/summary", headers=w["f"]["headers"]).json()
    assert s["total"] == 1 and s["by_status"]["received"] == 1  # only doc4 is in Finance
    rows = client.get(f"{DASH}/by-department", headers=w["f"]["headers"]).json()
    assert [r["department_name"] for r in rows] == ["Finance"]
    assert {
        d["title"] for d in client.get(f"{DASH}/bottlenecks", headers=w["f"]["headers"]).json()["longest_held"]
    } == {"Doc four"}
    nodept = add_user(client, w["owner"]["headers"], "staff")
    assert client.get(f"{DASH}/summary", headers=nodept["headers"]).json()["total"] == 0


def test_recent_activity_is_admin_only_with_names(client, db):
    w = _world(client, db)
    for i in range(5):  # make sure there are more than 20 events
        create_document(client, w["owner"]["headers"], f"Extra {i}")
    r = client.get(f"{DASH}/recent-activity", headers=w["owner"]["headers"])
    assert r.status_code == 200 and len(r.json()) == 20  # only the last 20
    assert r.json()[0]["action"] == "document.created" and r.json()[0]["details"]["title"] == "Extra 4"  # newest first
    assert all(e["user_name"] for e in r.json())
    assert client.get(f"{DASH}/recent-activity", headers=w["r"]["headers"]).status_code == 403


def test_dashboards_are_tenant_isolated(client, db):
    _world(client, db)
    other = signup(client)
    oh = other["headers"]
    s = client.get(f"{DASH}/summary", headers=oh).json()
    assert s["total"] == 0 and s["overdue"] == 0 and s["pending_acknowledgements"] == 0
    assert client.get(f"{DASH}/by-department", headers=oh).json() == []
    assert client.get(f"{DASH}/bottlenecks", headers=oh).json() == {
        "longest_held": [],
        "slowest_acknowledging_departments": [],
    }
    assert client.get(f"{DASH}/trends", headers=oh).json()["total_created"] == 0
    assert all(e["action"].startswith("user.") for e in client.get(f"{DASH}/recent-activity", headers=oh).json())
