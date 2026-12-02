"""End-to-end checks of the endpoints the frontend uses: workspace, ops, upload, plan limits, privacy."""
import uuid


def signup(client, name="Ada"):
    email = f"{uuid.uuid4().hex[:8]}@example.com"
    r = client.post("/api/auth/sign-up", json={"email": email, "password": "correct-horse", "name": name})
    assert r.status_code == 200, r.text
    return email, {"Authorization": f"Bearer {r.json()['token']}"}


PAPER = {
    "title": "Attention Is All You Need", "authors": [{"given": "Ashish", "family": "Vaswani"}], "year": 2017,
    "venue": "NeurIPS", "abstract": "", "doi": "10.48550/arXiv.1706.03762", "url": "", "tags": ["nlp", "transformers"],
    "status": "unread", "priority": "high", "progress": 0, "summary": "", "notes": "secret notes", "takeaways": [],
    "questions": [], "tasks": [{"id": "t1", "text": "Read section 3", "done": False}], "metadataSource": "manual",
}


def ops(client, h, *items):
    return client.post("/api/ops", json={"ops": list(items)}, headers=h)


def test_requires_sign_in(client):
    assert client.get("/api/workspace").status_code == 401
    assert client.get("/api/workspace", headers={"Authorization": "Bearer nonsense"}).status_code == 401


def test_new_account_gets_empty_workspace(client):
    email, h = signup(client)
    r = client.get("/api/workspace", headers=h)
    assert r.status_code == 200
    ws = r.json()["workspace"]
    assert r.json()["email"] == email
    assert ws["profile"]["name"] == "Ada" and ws["plan"] == "standard" and ws["papers"] == []


def test_create_update_delete_paper(client):
    _, h = signup(client)
    pid = str(uuid.uuid4())
    assert ops(client, h, {"type": "paper.create", "id": pid, "data": PAPER}).status_code == 200
    p = client.get("/api/workspace", headers=h).json()["workspace"]["papers"][0]
    assert p["title"] == PAPER["title"] and sorted(p["tags"]) == ["nlp", "transformers"] and p["notes"] == "secret notes"
    assert len(p["tasks"]) == 1

    assert ops(client, h, {"type": "paper.update", "ids": [pid], "data": {"status": "read", "tags": ["nlp"], "notes": "updated"}}).status_code == 200
    p = client.get("/api/workspace", headers=h).json()["workspace"]["papers"][0]
    assert p["status"] == "read" and p["tags"] == ["nlp"] and p["notes"] == "updated" and p["year"] == 2017

    assert ops(client, h, {"type": "paper.delete", "ids": [pid]}).status_code == 200
    assert client.get("/api/workspace", headers=h).json()["workspace"]["papers"] == []


def test_validation_errors_are_readable(client):
    _, h = signup(client)
    r = ops(client, h, {"type": "paper.create", "id": "x", "data": {**PAPER, "title": ""}})
    assert r.status_code == 400 and "error" in r.json()


def test_users_cannot_touch_each_others_papers(client):
    _, alice = signup(client)
    _, bob = signup(client)
    pid = str(uuid.uuid4())
    ops(client, alice, {"type": "paper.create", "id": pid, "data": PAPER})
    ops(client, bob, {"type": "paper.update", "ids": [pid], "data": {"title": "hacked"}})
    ops(client, bob, {"type": "paper.delete", "ids": [pid]})
    assert client.get("/api/workspace", headers=bob).json()["workspace"]["papers"] == []
    assert client.get("/api/workspace", headers=alice).json()["workspace"]["papers"][0]["title"] == PAPER["title"]


def test_premium_features_are_blocked_on_standard(client):
    _, h = signup(client)
    r = ops(client, h, {"type": "view.upsert", "id": "v1", "name": "Unread", "query": "", "filters": {}})
    assert r.status_code == 402 and "Premium" in r.json()["error"]


def test_a_failed_batch_saves_nothing(client):
    _, h = signup(client)
    pid = str(uuid.uuid4())
    r = ops(client, h, {"type": "paper.create", "id": pid, "data": PAPER},
            {"type": "view.upsert", "id": "v1", "name": "x", "query": "", "filters": {}})
    assert r.status_code == 402
    assert client.get("/api/workspace", headers=h).json()["workspace"]["papers"] == []


def test_pdf_upload_open_and_remove(client):
    _, h = signup(client)
    pid = str(uuid.uuid4())
    ops(client, h, {"type": "paper.create", "id": pid, "data": PAPER})
    bad = client.post("/api/upload", headers=h, data={"paperId": pid}, files={"file": ("x.pdf", b"not a pdf", "application/pdf")})
    assert bad.status_code == 415
    ok = client.post("/api/upload", headers=h, data={"paperId": pid}, files={"file": ("paper.pdf", b"%PDF-1.4 hello", "application/pdf")})
    assert ok.status_code == 200 and ok.json()["pdf"]["size"] == 14
    url = client.get(f"/api/upload?paperId={pid}", headers=h).json()["url"]
    f = client.get(url.split("8000", 1)[1])
    assert f.status_code == 200 and f.content.startswith(b"%PDF-")
    assert client.delete(f"/api/upload?paperId={pid}", headers=h).status_code == 200
    assert client.get(f"/api/upload?paperId={pid}", headers=h).status_code == 404


def test_delete_account(client):
    email, h = signup(client)
    assert client.delete("/api/account", headers=h).status_code == 200
    assert client.get("/api/workspace", headers=h).status_code == 401
    assert client.post("/api/auth/sign-in", json={"email": email, "password": "correct-horse"}).status_code == 401
