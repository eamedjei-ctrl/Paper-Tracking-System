"""Helpers that create organizations and users through the real API, the same way a customer would."""

import itertools

PASSWORD = "correct-horse-1"
_counter = itertools.count(1)


def auth_headers(tokens: dict) -> dict:
    return {"Authorization": f"Bearer {tokens['access_token']}"}


def signup(client, org_name: str | None = None, email: str | None = None, prefix: str | None = None) -> dict:
    """Create an organization + owner. Returns the token response plus 'headers' and 'email'."""
    n = next(_counter)
    email = email or f"owner{n}@example.com"
    r = client.post(
        "/api/v1/auth/signup",
        json={
            "organization_name": org_name or f"Test Org {n}",
            "tracking_prefix": prefix or f"TO{n}",
            "full_name": f"Owner {n}",
            "email": email,
            "password": PASSWORD,
        },
    )
    assert r.status_code == 201, r.text
    tokens = r.json()
    return {**tokens, "headers": auth_headers(tokens), "email": email}


def invite(client, headers: dict, email: str | None = None, role: str = "staff") -> dict:
    email = email or f"user{next(_counter)}@example.com"
    r = client.post("/api/v1/invitations", json={"email": email, "role": role}, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


def token_from(invitation: dict) -> str:
    return invitation["invite_url"].split("token=")[1]


def add_user(client, owner_headers: dict, role: str = "staff") -> dict:
    """Invite + accept: returns the new user's tokens, headers and id."""
    inv = invite(client, owner_headers, role=role)
    r = client.post(
        "/api/v1/invitations/accept",
        json={"token": token_from(inv), "full_name": f"{role.title()} Person", "password": PASSWORD},
    )
    assert r.status_code == 201, r.text
    tokens = r.json()
    headers = auth_headers(tokens)
    me = client.get("/api/v1/auth/me", headers=headers).json()
    return {**tokens, "headers": headers, "id": me["id"], "email": inv["email"]}


def me(client, headers: dict) -> dict:
    return client.get("/api/v1/auth/me", headers=headers).json()


DEPTS = "/api/v1/departments"
DOCS = "/api/v1/documents"


def create_department(client, headers: dict, name: str | None = None, **extra) -> dict:
    r = client.post(DEPTS, json={"name": name or f"Department {next(_counter)}", **extra}, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


def set_department(client, admin_headers: dict, user_id: str, department_id: str | None) -> None:
    """Put a user into a department (done by an admin/owner)."""
    r = client.patch(f"/api/v1/users/{user_id}", json={"department_id": department_id}, headers=admin_headers)
    assert r.status_code == 200, r.text


def create_document(client, headers: dict, title: str | None = None, **extra) -> dict:
    r = client.post(DOCS, json={"title": title or f"Document {next(_counter)}", **extra}, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


def change_status(client, headers: dict, doc_id: str, status: str, remarks: str | None = None):
    return client.patch(f"{DOCS}/{doc_id}/status", json={"status": status, "remarks": remarks}, headers=headers)


MOVES = "/api/v1/movements"


def transfer(client, headers: dict, doc_id: str, to_user_id: str, **extra):
    return client.post(f"{DOCS}/{doc_id}/transfer", json={"to_user_id": to_user_id, **extra}, headers=headers)
