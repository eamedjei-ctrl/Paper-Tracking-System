"""Roles: who may do what inside one organization."""

from tests.factories import add_user, me, signup

USERS = "/api/v1/users"
ORG = "/api/v1/organization"


def test_admin_can_list_users_paginated(client):
    org = signup(client)
    add_user(client, org["headers"], "staff")
    add_user(client, org["headers"], "viewer")
    r = client.get(f"{USERS}?page=1&size=2", headers=org["headers"])
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 3 and body["page"] == 1 and body["size"] == 2 and len(body["items"]) == 2
    assert all("hashed_password" not in u for u in body["items"])


def test_staff_and_viewer_cannot_manage_users(client):
    org = signup(client)
    owner_id = me(client, org["headers"])["id"]
    for role in ("staff", "viewer"):
        u = add_user(client, org["headers"], role)
        assert client.get(USERS, headers=u["headers"]).status_code == 403
        assert (
            client.patch(f"{USERS}/{owner_id}", json={"full_name": "Hacked"}, headers=u["headers"]).status_code == 403
        )
        assert client.delete(f"{USERS}/{owner_id}", headers=u["headers"]).status_code == 403
        assert client.get(f"{USERS}/{owner_id}", headers=u["headers"]).status_code == 403
        assert client.get(f"{USERS}/{u['id']}", headers=u["headers"]).status_code == 200  # yourself is fine


def test_staff_cannot_invite(client):
    org = signup(client)
    staff = add_user(client, org["headers"], "staff")
    r = client.post("/api/v1/invitations", json={"email": "x@example.com"}, headers=staff["headers"])
    assert r.status_code == 403 and r.json()["error"]["code"] == "forbidden"


def test_organization_read_and_edit_permissions(client):
    org = signup(client)
    viewer = add_user(client, org["headers"], "viewer")
    admin = add_user(client, org["headers"], "admin")
    assert client.get(ORG, headers=viewer["headers"]).status_code == 200
    assert client.patch(ORG, json={"name": "Nope"}, headers=viewer["headers"]).status_code == 403
    r = client.patch(ORG, json={"name": "New Name", "timezone": "Africa/Lagos"}, headers=admin["headers"])
    assert r.status_code == 200 and r.json()["name"] == "New Name" and r.json()["timezone"] == "Africa/Lagos"
    assert client.patch(ORG, json={"timezone": "Mars/Base"}, headers=admin["headers"]).status_code == 422


def test_admin_can_change_staff_role_but_not_create_owners(client):
    org = signup(client)
    admin = add_user(client, org["headers"], "admin")
    staff = add_user(client, org["headers"], "staff")
    r = client.patch(f"{USERS}/{staff['id']}", json={"role": "viewer"}, headers=admin["headers"])
    assert r.status_code == 200 and r.json()["role"] == "viewer"
    r = client.patch(f"{USERS}/{staff['id']}", json={"role": "owner"}, headers=admin["headers"])
    assert r.status_code == 403
    owner_id = me(client, org["headers"])["id"]
    assert client.patch(f"{USERS}/{owner_id}", json={"role": "staff"}, headers=admin["headers"]).status_code == 403
    r = client.post("/api/v1/invitations", json={"email": "o@example.com", "role": "owner"}, headers=admin["headers"])
    assert r.status_code == 403


def test_owner_can_make_another_owner(client):
    org = signup(client)
    staff = add_user(client, org["headers"], "staff")
    r = client.patch(f"{USERS}/{staff['id']}", json={"role": "owner"}, headers=org["headers"])
    assert r.status_code == 200 and r.json()["role"] == "owner"


def test_nobody_can_change_their_own_role(client):
    org = signup(client)
    admin = add_user(client, org["headers"], "admin")
    r = client.patch(f"{USERS}/{admin['id']}", json={"role": "staff"}, headers=admin["headers"])
    assert r.status_code == 403
    owner_id = me(client, org["headers"])["id"]
    assert client.patch(f"{USERS}/{owner_id}", json={"role": "admin"}, headers=org["headers"]).status_code == 403


def test_last_owner_cannot_be_removed(client):
    """Every way of removing the only owner through the API is refused."""
    org = signup(client)
    owner_id = me(client, org["headers"])["id"]
    admin = add_user(client, org["headers"], "admin")
    attempts = [
        client.patch(f"{USERS}/{owner_id}", json={"role": "admin"}, headers=org["headers"]),  # demote self
        client.patch(f"{USERS}/{owner_id}", json={"is_active": False}, headers=org["headers"]),  # deactivate self
        client.delete(f"{USERS}/{owner_id}", headers=org["headers"]),  # delete self
        client.patch(f"{USERS}/{owner_id}", json={"role": "staff"}, headers=admin["headers"]),  # admin demotes
        client.delete(f"{USERS}/{owner_id}", headers=admin["headers"]),  # admin deletes
    ]
    assert [r.status_code for r in attempts] == [403] * 5
    assert me(client, org["headers"])["role"] == "owner"


def test_with_two_owners_one_can_remove_the_other(client):
    org = signup(client)
    owner_id = me(client, org["headers"])["id"]
    second = add_user(client, org["headers"], "owner")
    assert client.delete(f"{USERS}/{owner_id}", headers=second["headers"]).status_code == 204


def test_last_owner_rule_in_the_service(client, db):
    """Safety net below the API: the service itself refuses to leave an org with no active owner."""
    import pytest

    from app.core.exceptions import Conflict
    from app.core.tenancy import Tenant
    from app.models import User, UserRole
    from app.schemas.user import UserUpdate
    from app.services.user import UserService

    signup(client)
    owner = db.query(User).one()
    other_owner = User(role=UserRole.OWNER, organization_id=owner.organization_id)  # not saved, not active-counted
    service = UserService(db, Tenant(owner.organization_id))
    with pytest.raises(Conflict):
        service.delete(other_owner, owner.id)
    with pytest.raises(Conflict):
        service.update(other_owner, owner.id, UserUpdate(role=UserRole.STAFF))


def test_user_cannot_delete_themselves_and_deleted_user_is_logged_out(client):
    org = signup(client)
    owner_id = me(client, org["headers"])["id"]
    assert client.delete(f"{USERS}/{owner_id}", headers=org["headers"]).status_code == 403
    staff = add_user(client, org["headers"], "staff")
    assert client.delete(f"{USERS}/{staff['id']}", headers=org["headers"]).status_code == 204
    assert client.get(f"{USERS}/{staff['id']}", headers=org["headers"]).status_code == 404  # soft-deleted = hidden
    assert client.get("/api/v1/auth/me", headers=staff["headers"]).status_code == 401
    r = client.post("/api/v1/auth/refresh", json={"refresh_token": staff["refresh_token"]})
    assert r.status_code == 401
