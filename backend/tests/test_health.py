"""Phase 1 checks: the server starts, the database answers, errors have the agreed shape."""


def test_health_ok(client):
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "database": "ok", "redis": "not_configured"}


def test_every_response_has_a_request_id(client):
    r = client.get("/api/v1/health")
    assert len(r.headers["x-request-id"]) > 0
    # an ID sent by the caller is kept, so logs across systems line up
    assert client.get("/api/v1/health", headers={"X-Request-ID": "abc123"}).headers["x-request-id"] == "abc123"


def test_errors_use_one_format(client):
    r = client.get("/api/v1/does-not-exist")
    assert r.status_code == 404
    assert set(r.json()["error"]) == {"code", "message", "details"}
    assert r.json()["error"]["code"] == "not_found"


def test_health_reports_redis_down(client, monkeypatch):
    from app.api.v1.routers import health

    monkeypatch.setattr(health, "redis_status", lambda: "down")
    r = client.get("/api/v1/health")
    assert r.status_code == 503 and r.json()["status"] == "degraded"


def test_docs_are_available(client):
    assert client.get("/docs").status_code == 200
    assert "/api/v1/health" in client.get("/openapi.json").json()["paths"]
