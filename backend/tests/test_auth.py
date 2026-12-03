"""Signup, login, tokens, logout and passwords."""

import logging
from datetime import timedelta

from app.db.base import utcnow
from app.models import Organization, RefreshToken, User
from tests.factories import PASSWORD, auth_headers, signup

API = "/api/v1/auth"


def test_signup_creates_org_and_owner(client, db):
    org = signup(client, org_name="Kido Paper Works", email="Ama@Example.com", prefix="KPW")
    assert org["token_type"] == "bearer" and org["expires_in"] == 15 * 60

    me = client.get(f"{API}/me", headers=org["headers"]).json()
    assert me["email"] == "ama@example.com"  # stored lowercase
    assert me["role"] == "owner"
    assert me["organization"]["tracking_prefix"] == "KPW"
    assert me["organization"]["timezone"] == "Africa/Accra"
    assert me["organization"]["slug"] == "kido-paper-works"
    # 14-day trial starts at signup
    org_row = db.query(Organization).one()
    from app.db.timeutil import as_utc

    trial_left = as_utc(org_row.trial_ends_at) - utcnow()
    assert timedelta(days=13, hours=23) < trial_left <= timedelta(days=14)
    assert "hashed_password" not in me and "password" not in str(me)

    # the password is stored as a bcrypt hash, never in plain text
    user = db.query(User).one()
    assert user.hashed_password.startswith("$2") and PASSWORD not in user.hashed_password


def test_signup_slug_gets_suffix_and_prefix_must_be_unique(client, db):
    signup(client, org_name="Kido", prefix="KIDO")
    signup(client, org_name="Kido", prefix="KIDO2")
    orgs = db.query(Organization).order_by(Organization.created_at).all()
    assert [o.slug for o in orgs] == ["kido", "kido-2"]
    body = {
        "organization_name": "Another Org",
        "tracking_prefix": "KIDO",
        "full_name": "X Y",
        "email": "z@example.com",
        "password": PASSWORD,
    }
    r = client.post(f"{API}/signup", json=body)
    assert r.status_code == 409 and r.json()["error"]["code"] == "prefix_taken"


def test_signup_rejects_duplicate_email_short_password_and_bad_prefix(client):
    signup(client, email="dup@example.com")
    body = {
        "organization_name": "Other",
        "tracking_prefix": "OTH",
        "full_name": "X Y",
        "email": "DUP@example.com",
        "password": PASSWORD,
    }
    r = client.post(f"{API}/signup", json=body)
    assert r.status_code == 409 and r.json()["error"]["code"] == "email_taken"

    r = client.post(f"{API}/signup", json={**body, "email": "new@example.com", "password": "short"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"

    for bad in ["ab", "A", "TOOLONGPREFIX", "KI-DO"]:  # lowercase, too short/long, symbols
        r = client.post(f"{API}/signup", json={**body, "email": "new@example.com", "tracking_prefix": bad})
        assert r.status_code == 422, bad


def test_login_and_wrong_password(client):
    signup(client, email="log@example.com")
    r = client.post(f"{API}/login", json={"email": "LOG@example.com", "password": PASSWORD})
    assert r.status_code == 200
    assert client.get(f"{API}/me", headers=auth_headers(r.json())).status_code == 200

    wrong = client.post(f"{API}/login", json={"email": "log@example.com", "password": "nope-nope"})
    unknown = client.post(f"{API}/login", json={"email": "ghost@example.com", "password": "nope-nope"})
    # same answer for wrong password and unknown email
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_me_requires_a_valid_token(client):
    assert client.get(f"{API}/me").status_code == 401
    r = client.get(f"{API}/me", headers={"Authorization": "Bearer not-a-jwt"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "invalid_token"


def test_expired_access_token_is_rejected(client, db):
    import jwt

    from app.core.config import get_settings

    org = signup(client)
    user = db.query(User).one()
    expired = jwt.encode(
        {
            "sub": str(user.id),
            "organization_id": str(user.organization_id),
            "role": "owner",
            "type": "access",
            "exp": utcnow() - timedelta(minutes=1),
        },
        get_settings().jwt_secret,
        algorithm="HS256",
    )
    assert org["access_token"] != expired
    r = client.get(f"{API}/me", headers={"Authorization": f"Bearer {expired}"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "token_expired"


def test_refresh_rotates_the_token(client):
    org = signup(client)
    r = client.post(f"{API}/refresh", json={"refresh_token": org["refresh_token"]})
    assert r.status_code == 200
    new = r.json()
    assert new["refresh_token"] != org["refresh_token"]
    assert client.get(f"{API}/me", headers=auth_headers(new)).status_code == 200
    # the new refresh token works once more
    assert client.post(f"{API}/refresh", json={"refresh_token": new["refresh_token"]}).status_code == 200


def test_reusing_a_rotated_refresh_token_revokes_the_whole_family(client, db):
    org = signup(client)
    second = client.post(f"{API}/refresh", json={"refresh_token": org["refresh_token"]}).json()

    # an attacker replays the OLD token
    r = client.post(f"{API}/refresh", json={"refresh_token": org["refresh_token"]})
    assert r.status_code == 401
    # ...so even the legitimate newest token no longer works
    assert client.post(f"{API}/refresh", json={"refresh_token": second["refresh_token"]}).status_code == 401
    assert all(t.revoked for t in db.query(RefreshToken).all())


def test_refresh_tokens_are_stored_hashed(client, db):
    org = signup(client)
    stored = db.query(RefreshToken).one()
    assert stored.token_hash != org["refresh_token"] and len(stored.token_hash) == 64


def test_expired_refresh_token_is_rejected(client, db):
    org = signup(client)
    stored = db.query(RefreshToken).one()
    stored.expires_at = utcnow() - timedelta(seconds=1)
    db.commit()
    assert client.post(f"{API}/refresh", json={"refresh_token": org["refresh_token"]}).status_code == 401


def test_logout_revokes_refresh_token(client):
    org = signup(client)
    assert client.post(f"{API}/logout", json={"refresh_token": org["refresh_token"]}).status_code == 204
    assert client.post(f"{API}/refresh", json={"refresh_token": org["refresh_token"]}).status_code == 401


def _reset_link_token(caplog=None) -> str:
    """The token from the last password-reset email (tests use a fake email outbox)."""
    from app.integrations.email import MemoryEmailBackend

    mail = [e for e in MemoryEmailBackend.outbox if "reset-password?token=" in e.text][-1]
    return mail.text.split("token=")[1].split()[0]


def test_forgot_and_reset_password(client, caplog):
    org = signup(client, email="forgot@example.com")
    with caplog.at_level(logging.INFO, logger="app.auth"):
        r = client.post(f"{API}/forgot-password", json={"email": "forgot@example.com"})
    assert r.status_code == 200
    token = _reset_link_token(caplog)

    r = client.post(f"{API}/reset-password", json={"token": token, "new_password": "brand-new-pass"})
    assert r.status_code == 200
    # old password fails, new one works, old sessions are logged out
    assert client.post(f"{API}/login", json={"email": "forgot@example.com", "password": PASSWORD}).status_code == 401
    assert (
        client.post(f"{API}/login", json={"email": "forgot@example.com", "password": "brand-new-pass"}).status_code
        == 200
    )
    assert client.post(f"{API}/refresh", json={"refresh_token": org["refresh_token"]}).status_code == 401
    # the link works only once
    r = client.post(f"{API}/reset-password", json={"token": token, "new_password": "another-pass"})
    assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_reset_token"


def test_forgot_password_does_not_reveal_unknown_emails(client):
    signup(client, email="known@example.com")
    known = client.post(f"{API}/forgot-password", json={"email": "known@example.com"})
    unknown = client.post(f"{API}/forgot-password", json={"email": "nobody@example.com"})
    assert known.status_code == unknown.status_code == 200
    assert known.json() == unknown.json()


def test_expired_reset_token_is_rejected(client, db, caplog):
    from app.models import PasswordResetToken

    signup(client, email="late@example.com")
    with caplog.at_level(logging.INFO, logger="app.auth"):
        client.post(f"{API}/forgot-password", json={"email": "late@example.com"})
    row = db.query(PasswordResetToken).one()
    row.expires_at = utcnow() - timedelta(minutes=1)
    db.commit()
    r = client.post(f"{API}/reset-password", json={"token": _reset_link_token(caplog), "new_password": "whatever-1"})
    assert r.status_code == 400


def test_rate_limit_on_login(client):
    from app.core.rate_limit import limiter

    limiter.enabled = True
    limiter.reset()
    try:
        codes = [
            client.post(f"{API}/login", json={"email": "x@example.com", "password": "wrong-pass"}).status_code
            for _ in range(11)
        ]
    finally:
        limiter.enabled = False
        limiter.reset()
    assert codes[:5] == [401] * 5  # default limit: 5 per minute
    assert codes[5] == 429 and 429 in codes[5:]


def test_access_token_claims(client, db):
    import jwt

    org = signup(client)
    claims = jwt.decode(org["access_token"], options={"verify_signature": False})
    user = db.query(User).one()
    assert claims["sub"] == str(user.id)
    assert claims["organization_id"] == str(user.organization_id)
    assert claims["role"] == "owner" and claims["type"] == "access"
    assert claims["exp"] - claims["iat"] == 15 * 60


def test_inactive_user_is_rejected(client, db):
    org = signup(client, email="sleepy@example.com")
    user = db.query(User).one()
    user.is_active = False
    db.commit()
    r = client.post(f"{API}/login", json={"email": "sleepy@example.com", "password": PASSWORD})
    assert r.status_code == 403 and r.json()["error"]["code"] == "account_inactive"
    assert client.get(f"{API}/me", headers=org["headers"]).status_code == 401
    assert client.post(f"{API}/refresh", json={"refresh_token": org["refresh_token"]}).status_code == 401


def test_inactive_organization_is_rejected(client, db):
    org = signup(client, email="suspended@example.com")
    db.query(Organization).one().is_active = False
    db.commit()
    r = client.post(f"{API}/login", json={"email": "suspended@example.com", "password": PASSWORD})
    assert r.status_code == 403 and r.json()["error"]["code"] == "organization_inactive"
    assert client.get(f"{API}/me", headers=org["headers"]).status_code == 403
    assert client.post(f"{API}/refresh", json={"refresh_token": org["refresh_token"]}).status_code == 401
