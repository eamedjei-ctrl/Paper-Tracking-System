"""Tracking numbers and status rules."""

import re
from datetime import UTC, datetime

import pytest

from app.services import tracking
from tests.factories import DOCS, add_user, change_status, create_document, signup


def _year() -> int:
    return datetime.now(UTC).year  # the test org's timezone is Africa/Accra = UTC


# ---------- tracking numbers ----------


def test_numbers_are_sequential_formatted_and_unique(client):
    owner = signup(client, prefix="KNUST")
    numbers = [create_document(client, owner["headers"])["tracking_number"] for _ in range(3)]
    y = _year()
    assert numbers == [f"KNUST-{y}-0001", f"KNUST-{y}-0002", f"KNUST-{y}-0003"]
    assert all(re.fullmatch(r"KNUST-\d{4}-\d{4,}", n) for n in numbers)


def test_each_organization_counts_on_its_own(client):
    a = signup(client, prefix="ORGA")
    b = signup(client, prefix="ORGB")
    y = _year()
    assert create_document(client, a["headers"])["tracking_number"] == f"ORGA-{y}-0001"
    assert create_document(client, b["headers"])["tracking_number"] == f"ORGB-{y}-0001"
    assert create_document(client, a["headers"])["tracking_number"] == f"ORGA-{y}-0002"


def test_new_year_restarts_at_0001(client, monkeypatch):
    owner = signup(client, prefix="ROLL")
    monkeypatch.setattr(tracking, "now_utc", lambda: datetime(2030, 12, 31, 23, 59, tzinfo=UTC))
    assert create_document(client, owner["headers"])["tracking_number"] == "ROLL-2030-0001"
    assert create_document(client, owner["headers"])["tracking_number"] == "ROLL-2030-0002"
    monkeypatch.setattr(tracking, "now_utc", lambda: datetime(2031, 1, 1, 0, 1, tzinfo=UTC))
    assert create_document(client, owner["headers"])["tracking_number"] == "ROLL-2031-0001"


def test_sequence_grows_beyond_four_digits():
    assert tracking.format_tracking_number("KIDO", 2026, 42) == "KIDO-2026-0042"
    assert tracking.format_tracking_number("KIDO", 2026, 12345) == "KIDO-2026-12345"


def test_year_uses_the_organizations_timezone(monkeypatch):
    class Org:
        timezone = "Pacific/Kiritimati"  # UTC+14: already next year at 11pm UTC on 31 Dec

    monkeypatch.setattr(tracking, "now_utc", lambda: datetime(2030, 12, 31, 23, 0, tzinfo=UTC))
    assert tracking.current_year(Org()) == 2031
    Org.timezone = "Africa/Accra"
    assert tracking.current_year(Org()) == 2030


# ---------- status rules ----------


@pytest.mark.parametrize(
    "path",
    [
        ["in_review", "approved", "archived"],
        ["in_review", "rejected", "archived"],
        ["in_review", "rejected", "in_review", "approved"],
    ],
)
def test_valid_transitions(client, path):
    owner = signup(client)
    doc = create_document(client, owner["headers"])
    assert doc["status"] == "received"
    for s in path:
        r = change_status(client, owner["headers"], doc["id"], s, remarks="ok")
        assert r.status_code == 200, r.text
        assert r.json()["status"] == s


@pytest.mark.parametrize(
    ("path", "bad"),
    [
        ([], "approved"),  # received -> approved (must be reviewed first)
        ([], "archived"),
        ([], "received"),  # same status
        (["in_review"], "archived"),
        (["in_review", "approved"], "rejected"),
        (["in_review", "approved", "archived"], "received"),
        (["in_review", "approved", "archived"], "in_review"),
    ],
)
def test_invalid_transitions_are_400(client, path, bad):
    owner = signup(client)
    doc = create_document(client, owner["headers"])
    for s in path:
        assert change_status(client, owner["headers"], doc["id"], s).status_code == 200
    r = change_status(client, owner["headers"], doc["id"], bad)
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "invalid_status_transition"
    assert r.json()["error"]["message"].startswith("Cannot change status from ")


def test_invalid_transition_message(client):
    owner = signup(client)
    doc = create_document(client, owner["headers"])
    for s in ("in_review", "approved", "archived"):
        change_status(client, owner["headers"], doc["id"], s)
    r = change_status(client, owner["headers"], doc["id"], "received")
    assert r.json()["error"]["message"] == "Cannot change status from Archived to Received"


def test_unknown_status_value_is_422(client):
    owner = signup(client)
    doc = create_document(client, owner["headers"])
    assert change_status(client, owner["headers"], doc["id"], "In Review").status_code == 422


def test_only_holder_or_admin_changes_status(client):
    owner = signup(client)
    staff = add_user(client, owner["headers"], "staff")
    other_staff = add_user(client, owner["headers"], "staff")
    admin = add_user(client, owner["headers"], "admin")
    doc = create_document(client, staff["headers"])  # staff is the holder
    assert change_status(client, other_staff["headers"], doc["id"], "in_review").status_code == 403
    assert change_status(client, staff["headers"], doc["id"], "in_review").status_code == 200
    assert change_status(client, admin["headers"], doc["id"], "approved").status_code == 200


def test_archived_documents_cannot_be_edited(client):
    owner = signup(client)
    doc = create_document(client, owner["headers"])
    for s in ("in_review", "approved", "archived"):
        change_status(client, owner["headers"], doc["id"], s)
    r = client.patch(f"{DOCS}/{doc['id']}", json={"title": "Changed"}, headers=owner["headers"])
    assert r.status_code == 409 and r.json()["error"]["code"] == "document_archived"
