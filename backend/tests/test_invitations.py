"""Invitations: create, accept, expire, revoke, reuse."""

import logging
from datetime import timedelta

from app.db.base import utcnow
from app.models import Invitation
from tests.factories import PASSWORD, add_user, invite, me, signup, token_from

INV = "/api/v1/invitations"


def _accept(client, token: str):
    return client.post(f"{INV}/accept", json={"token": token, "full_name": "New Person", "password": PASSWORD})


def test_invite_and_accept_joins_the_right_org_with_the_right_role(client, caplog):
    org = signup(client)
    with caplog.at_level(logging.INFO, logger="app.invitations"):
        inv = invite(client, org["headers"], email="New@Example.com", role="viewer")
    assert inv["status"] == "pending" and inv["email"] == "new@example.com"
    assert any("invitation link" in r.getMessage() for r in caplog.records)  # logged to the console

    r = _accept(client, token_from(inv))
    assert r.status_code == 201
    new_me = me(client, {"Authorization": f"Bearer {r.json()['access_token']}"})
    assert new_me["role"] == "viewer"
    assert new_me["organization_id"] == me(client, org["headers"])["organization_id"]

    listed = client.get(INV, headers=org["headers"]).json()
    assert listed["total"] == 1 and listed["items"][0]["status"] == "accepted"
    assert "token_hash" not in listed["items"][0]


def test_invitation_valid_for_7_days(client, db):
    org = signup(client)
    invite(client, org["headers"])
    from app.db.timeutil import as_utc

    left = as_utc(db.query(Invitation).one().expires_at) - utcnow()
    assert timedelta(days=6, hours=23) < left <= timedelta(days=7)


def test_invitation_cannot_be_reused(client):
    org = signup(client)
    token = token_from(invite(client, org["headers"]))
    assert _accept(client, token).status_code == 201
    r = _accept(client, token)
    assert r.status_code == 400 and r.json()["error"]["code"] == "invitation_used"


def test_expired_invitation(client, db):
    org = signup(client)
    token = token_from(invite(client, org["headers"]))
    row = db.query(Invitation).one()
    row.expires_at = utcnow() - timedelta(minutes=1)
    db.commit()
    r = _accept(client, token)
    assert r.status_code == 400 and r.json()["error"]["code"] == "invitation_expired"
    assert client.get(INV, headers=org["headers"]).json()["items"][0]["status"] == "expired"


def test_revoked_invitation(client):
    org = signup(client)
    inv = invite(client, org["headers"])
    assert client.delete(f"{INV}/{inv['id']}", headers=org["headers"]).status_code == 204
    r = _accept(client, token_from(inv))
    assert r.status_code == 400 and r.json()["error"]["code"] == "invitation_revoked"


def test_unknown_token_and_existing_email(client):
    org = signup(client, email="taken@example.com")
    assert _accept(client, "made-up-token").status_code == 404
    r = client.post(INV, json={"email": "taken@example.com"}, headers=org["headers"])
    assert r.status_code == 409


def test_reinviting_replaces_the_old_invitation(client):
    org = signup(client)
    first = invite(client, org["headers"], email="again@example.com")
    second = invite(client, org["headers"], email="again@example.com")
    assert _accept(client, token_from(first)).status_code == 400  # old link cancelled
    assert _accept(client, token_from(second)).status_code == 201


def test_cannot_revoke_accepted_invitation(client):
    org = signup(client)
    inv = invite(client, org["headers"])
    _accept(client, token_from(inv))
    assert client.delete(f"{INV}/{inv['id']}", headers=org["headers"]).status_code == 409


def test_viewer_cannot_list_or_revoke_invitations(client):
    org = signup(client)
    viewer = add_user(client, org["headers"], "viewer")
    inv = invite(client, org["headers"])
    assert client.get(INV, headers=viewer["headers"]).status_code == 403
    assert client.delete(f"{INV}/{inv['id']}", headers=viewer["headers"]).status_code == 403
