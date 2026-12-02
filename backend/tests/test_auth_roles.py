import uuid

import jwt

from app.database import SessionLocal
from app.models import Admin, Collection, CollectionMember, CollectionPaper, Paper, User
from app.security import check_password, hash_password, make_token


def signup(client, email=None):
    email = email or f"{uuid.uuid4().hex[:8]}@example.com"
    r = client.post("/api/auth/sign-up", json={"email": email, "password": "correct-horse"})
    assert r.status_code == 200, r.text
    tok = r.json()["token"]
    return email, {"Authorization": f"Bearer {tok}"}, jwt.decode(tok, options={"verify_signature": False})["sub"]


def test_password_is_hashed(client):
    h = hash_password("correct-horse")
    assert h != "correct-horse" and h.startswith("$2")
    assert check_password("correct-horse", h) and not check_password("wrong", h)
    email, _, uid = signup(client)
    with SessionLocal() as db:
        assert db.get(User, uid).password_hash != "correct-horse"


def test_login_returns_token_with_expiry(client):
    email, _, _ = signup(client)
    r = client.post("/api/auth/sign-in", json={"email": email, "password": "correct-horse"})
    assert r.status_code == 200
    data = jwt.decode(r.json()["token"], "test-secret", algorithms=["HS256"])
    assert "exp" in data
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {r.json()['token']}"})
    assert me.status_code == 200 and me.json()["email"] == email
    assert client.post("/api/auth/sign-in", json={"email": email, "password": "nope"}).status_code == 401


def test_bad_token_401(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer garbage"}).status_code == 401
    forged = jwt.encode({"sub": "x", "v": 0, "kind": "session"}, "wrong-secret", algorithm="HS256")
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {forged}"}).status_code == 401
    expired = make_token("x", 0, minutes=-1)
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired}"}).status_code == 401


def _setup(client):
    """owner owns a paper in owner's shared collection; editor and viewer are members; stranger is unrelated."""
    users = {k: signup(client) for k in ("owner", "editor", "viewer", "stranger", "admin")}
    with SessionLocal() as db:
        oid = users["owner"][2]
        p = Paper(owner_id=oid, title="T")
        col = Collection(owner_id=oid, name="C", shared=True)
        db.add_all([p, col]); db.flush()
        db.add_all([CollectionPaper(collection_id=col.id, paper_id=p.id),
                    CollectionMember(collection_id=col.id, user_id=users["editor"][2], role="editor"),
                    CollectionMember(collection_id=col.id, user_id=users["viewer"][2], role="viewer"),
                    Admin(user_id=users["admin"][2])])
        db.commit()
        return users, p.id


def test_approve_roles(client):
    users, pid = _setup(client)
    assert client.post(f"/api/papers/{pid}/approve").status_code == 401
    assert client.post(f"/api/papers/{pid}/approve", headers=users["viewer"][1]).status_code == 403
    assert client.post(f"/api/papers/{pid}/approve", headers=users["owner"][1]).status_code == 403
    assert client.post(f"/api/papers/{pid}/approve", headers=users["stranger"][1]).status_code == 404
    r = client.post(f"/api/papers/{pid}/approve", headers=users["editor"][1])
    assert r.status_code == 200 and r.json()["approvedBy"] == users["editor"][2]
    assert client.post(f"/api/papers/{pid}/approve", headers=users["admin"][1]).status_code == 200


def test_transfer_roles(client):
    users, pid = _setup(client)
    to = {"email": users["stranger"][0]}
    assert client.post(f"/api/papers/{pid}/transfer", json=to, headers=users["editor"][1]).status_code == 403
    assert client.post(f"/api/papers/{pid}/transfer", json=to, headers=users["viewer"][1]).status_code == 403
    r = client.post(f"/api/papers/{pid}/transfer", json=to, headers=users["owner"][1])
    assert r.status_code == 200 and r.json()["ownerId"] == users["stranger"][2]
    # old owner lost the right; admin can still move it
    assert client.post(f"/api/papers/{pid}/transfer", json={"email": users["owner"][0]}, headers=users["owner"][1]).status_code in (403, 404)
    r = client.post(f"/api/papers/{pid}/transfer", json={"email": users["owner"][0]}, headers=users["admin"][1])
    assert r.status_code == 200
    with SessionLocal() as db:
        assert db.get(Paper, pid).owner_id == users["owner"][2]
