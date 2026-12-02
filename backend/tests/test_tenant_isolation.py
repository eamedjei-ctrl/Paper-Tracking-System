"""TENANT ISOLATION: Organization A must never see or change Organization B's data.

Every attempt to reach another organization's record must look exactly like
"that record doesn't exist" (404), so nothing leaks.
"""

import uuid

from tests.factories import add_user, invite, me, signup

USERS = "/api/v1/users"
INV = "/api/v1/invitations"


def _two_orgs(client):
    a = signup(client, org_name="Org A")
    b = signup(client, org_name="Org B")
    b_staff = add_user(client, b["headers"], "staff")
    return a, b, b_staff


def test_org_a_list_shows_only_its_own_users(client):
    a, b, b_staff = _two_orgs(client)
    emails = {u["email"] for u in client.get(USERS, headers=a["headers"]).json()["items"]}
    assert emails == {a["email"]}
    assert b_staff["email"] not in emails


def test_org_a_cannot_read_update_or_delete_org_b_users(client):
    a, b, b_staff = _two_orgs(client)
    b_owner_id = me(client, b["headers"])["id"]
    for target in (b_staff["id"], b_owner_id):
        assert client.get(f"{USERS}/{target}", headers=a["headers"]).status_code == 404
        r = client.patch(f"{USERS}/{target}", json={"full_name": "Hijacked"}, headers=a["headers"])
        assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
        assert client.patch(f"{USERS}/{target}", json={"role": "viewer"}, headers=a["headers"]).status_code == 404
        assert client.delete(f"{USERS}/{target}", headers=a["headers"]).status_code == 404
    # B's users are untouched
    assert me(client, b_staff["headers"])["full_name"] != "Hijacked"
    assert client.get(f"{USERS}/{b_staff['id']}", headers=b["headers"]).status_code == 200


def test_another_orgs_record_looks_exactly_like_a_missing_one(client):
    a, _, b_staff = _two_orgs(client)
    other = client.get(f"{USERS}/{b_staff['id']}", headers=a["headers"])
    missing = client.get(f"{USERS}/{uuid.uuid4()}", headers=a["headers"])
    assert other.status_code == missing.status_code == 404
    assert other.json() == missing.json()


def test_org_a_cannot_see_or_revoke_org_b_invitations(client):
    a, b, _ = _two_orgs(client)
    b_inv = invite(client, b["headers"], email="for-b@example.com")
    a_list = client.get(INV, headers=a["headers"]).json()
    assert all(i["id"] != b_inv["id"] for i in a_list["items"])
    assert client.delete(f"{INV}/{b_inv['id']}", headers=a["headers"]).status_code == 404
    b_list = client.get(INV, headers=b["headers"]).json()["items"]
    assert next(i for i in b_list if i["id"] == b_inv["id"])["status"] == "pending"


def test_organization_endpoint_is_always_your_own(client):
    a, b, _ = _two_orgs(client)
    assert client.get("/api/v1/organization", headers=a["headers"]).json()["name"] == "Org A"
    client.patch("/api/v1/organization", json={"name": "A Renamed"}, headers=a["headers"])
    assert client.get("/api/v1/organization", headers=b["headers"]).json()["name"] == "Org B"


def test_invited_user_joins_only_the_inviting_org(client):
    a, b, b_staff = _two_orgs(client)
    assert me(client, b_staff["headers"])["organization_id"] == me(client, b["headers"])["organization_id"]
    assert me(client, b_staff["headers"])["organization_id"] != me(client, a["headers"])["organization_id"]
