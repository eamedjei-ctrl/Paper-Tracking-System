"""Refresh token in an HttpOnly cookie (website) + CSRF double-submit protection."""

from tests.factories import PASSWORD, signup

AUTH = "/api/v1/auth"


def _login(client, email):
    r = client.post(f"{AUTH}/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200
    return r


def _set_cookie_headers(r) -> list[str]:
    return r.headers.get_list("set-cookie")


def test_login_sets_httponly_refresh_cookie_and_csrf_cookie(client):
    owner = signup(client)
    client.cookies.clear()
    r = _login(client, owner["email"])
    assert r.json()["access_token"] and r.json()["refresh_token"]  # body still works as before
    cookies = _set_cookie_headers(r)
    refresh = next(c for c in cookies if c.startswith("pt_refresh="))
    csrf = next(c for c in cookies if c.startswith("pt_csrf="))
    assert "HttpOnly" in refresh and "Path=/api/v1/auth" in refresh and "SameSite=lax" in refresh
    assert f"Max-Age={7 * 24 * 3600}" in refresh
    assert "Secure" not in refresh  # development over http
    assert "HttpOnly" not in csrf and "Path=/" in csrf
    assert r.headers["X-CSRF-Token"] == client.cookies.get("pt_csrf")


def test_refresh_via_cookie_rotates_and_resets_cookie(client):
    owner = signup(client)
    client.cookies.clear()
    _login(client, owner["email"])
    old_refresh = client.cookies.get("pt_refresh")
    r = client.post(f"{AUTH}/refresh", headers={"X-CSRF-Token": client.cookies.get("pt_csrf")})
    assert r.status_code == 200, r.text
    new_refresh = client.cookies.get("pt_refresh")
    assert new_refresh and new_refresh != old_refresh and r.json()["refresh_token"] == new_refresh
    # the old token no longer works (rotation)
    assert client.post(f"{AUTH}/refresh", json={"refresh_token": old_refresh}).status_code == 401


def test_cookie_refresh_without_or_with_wrong_csrf_is_403(client):
    owner = signup(client)
    client.cookies.clear()
    _login(client, owner["email"])
    r = client.post(f"{AUTH}/refresh")
    assert r.status_code == 403 and r.json()["error"]["code"] == "csrf_failed"
    assert client.post(f"{AUTH}/refresh", headers={"X-CSRF-Token": "guess"}).status_code == 403
    assert client.post(f"{AUTH}/logout", headers={"X-CSRF-Token": "guess"}).status_code == 403


def test_no_cookie_and_no_body_is_401(client):
    client.cookies.clear()
    assert client.post(f"{AUTH}/refresh").status_code == 401


def test_logout_clears_cookie_and_revokes(client):
    owner = signup(client)
    client.cookies.clear()
    _login(client, owner["email"])
    token = client.cookies.get("pt_refresh")
    r = client.post(f"{AUTH}/logout", headers={"X-CSRF-Token": client.cookies.get("pt_csrf")})
    assert r.status_code == 204
    cleared = _set_cookie_headers(r)
    assert any(c.startswith("pt_refresh=") and "Max-Age=0" in c for c in cleared)
    assert client.cookies.get("pt_refresh") is None
    assert client.post(f"{AUTH}/refresh", json={"refresh_token": token}).status_code == 401


def test_body_mode_still_works(client):
    owner = signup(client)
    client.cookies.clear()
    tokens = _login(client, owner["email"]).json()
    client.cookies.clear()  # an app that doesn't keep cookies
    r = client.post(f"{AUTH}/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert r.status_code == 200
    assert client.post(f"{AUTH}/logout", json={"refresh_token": r.json()["refresh_token"]}).status_code == 204


def test_signup_and_invitation_accept_set_the_cookie(client):
    client.cookies.clear()
    owner = signup(client)
    assert client.cookies.get("pt_refresh") == owner["refresh_token"]
    inv = client.post("/api/v1/invitations", json={"email": "new@example.com"}, headers=owner["headers"]).json()
    client.cookies.clear()
    r = client.post(
        "/api/v1/invitations/accept",
        json={"token": inv["invite_url"].split("token=")[1], "full_name": "New Person", "password": PASSWORD},
    )
    assert r.status_code == 201 and client.cookies.get("pt_refresh") == r.json()["refresh_token"]


def test_cors_preflight_allows_csrf_header_with_credentials(client):
    r = client.options(
        f"{AUTH}/refresh",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "x-csrf-token,content-type",
        },
    )
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert r.headers["access-control-allow-credentials"] == "true"
    assert "x-csrf-token" in r.headers["access-control-allow-headers"].lower()
