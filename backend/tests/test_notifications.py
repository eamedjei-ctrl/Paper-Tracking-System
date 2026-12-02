"""In-app notifications: only your own, unread first, mark read."""

import uuid

from tests.factories import add_user, create_document, signup, transfer

NOTES = "/api/v1/notifications"


def _setup(client):
    owner = signup(client)
    a = add_user(client, owner["headers"], "staff")
    b = add_user(client, owner["headers"], "staff")
    for i in range(3):
        doc = create_document(client, a["headers"], f"Doc {i}")
        transfer(client, a["headers"], doc["id"], b["id"])
    return owner, a, b


def test_list_count_and_mark_read(client):
    _, a, b = _setup(client)
    h = b["headers"]
    assert client.get(f"{NOTES}/unread-count", headers=h).json() == {"unread": 3}
    items = client.get(NOTES, headers=h).json()["items"]
    assert len(items) == 3 and all(not n["is_read"] for n in items)
    assert items[0]["message"].endswith(")") and "Doc 2" in items[0]["message"]  # newest first

    oldest = items[-1]["id"]
    r = client.patch(f"{NOTES}/{oldest}/read", headers=h)
    assert r.status_code == 200 and r.json()["is_read"] is True
    assert client.get(f"{NOTES}/unread-count", headers=h).json() == {"unread": 2}
    assert client.get(NOTES, headers=h).json()["items"][-1]["id"] == oldest  # read ones go last

    client.post(f"{NOTES}/read-all", headers=h)
    assert client.get(f"{NOTES}/unread-count", headers=h).json() == {"unread": 0}
    assert client.get(f"{NOTES}/unread-count", headers=a["headers"]).json() == {"unread": 0}


def test_only_your_own_notifications(client):
    owner, a, b = _setup(client)
    note_id = client.get(NOTES, headers=b["headers"]).json()["items"][0]["id"]
    assert client.get(NOTES, headers=a["headers"]).json()["total"] == 0
    assert client.get(NOTES, headers=owner["headers"]).json()["total"] == 0
    assert client.patch(f"{NOTES}/{note_id}/read", headers=a["headers"]).status_code == 404
    assert client.patch(f"{NOTES}/{note_id}/read", headers=owner["headers"]).status_code == 404
    other_org = signup(client)
    assert client.patch(f"{NOTES}/{note_id}/read", headers=other_org["headers"]).status_code == 404
    assert client.patch(f"{NOTES}/{uuid.uuid4()}/read", headers=b["headers"]).status_code == 404
