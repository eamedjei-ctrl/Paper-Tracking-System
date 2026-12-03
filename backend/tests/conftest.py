"""Shared test setup. Tests use their own throwaway SQLite database, never your real one."""

import os
import tempfile

os.environ["DATABASE_URL"] = f"sqlite:///{os.path.join(tempfile.mkdtemp(), 'test.db')}"
os.environ["REDIS_URL"] = ""
os.environ["ENVIRONMENT"] = "test"
os.environ["RATE_LIMIT_ENABLED"] = "false"  # tests log in many times quickly
os.environ["BCRYPT_ROUNDS"] = "4"  # fast hashing in tests (real default is 12)
os.environ["STORAGE_BACKEND"] = "local"
os.environ["UPLOAD_DIR"] = os.path.join(tempfile.mkdtemp(), "uploads")  # throwaway upload folder
os.environ["PUBLIC_APP_URL"] = "https://track.example.com"
os.environ["MAX_UPLOAD_MB"] = "1"  # small, so the "too big" test is fast
os.environ["JOBS_MODE"] = "inline"  # run email/SMS jobs immediately, no Redis needed
os.environ["EMAIL_BACKEND"] = "memory"  # never send real email in tests
os.environ["SMS_BACKEND"] = "memory"  # never send real SMS in tests
os.environ["JWT_SECRET"] = "test-secret-that-is-long-enough-for-hs256-signing"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import app.models  # noqa: E402, F401  (registers all tables)
from app.db.base import Base  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(autouse=True)
def fresh_database():
    """Every test starts with empty tables."""
    # users <-> departments point at each other, so switch foreign-key checks off while dropping.
    with engine.connect() as conn:
        conn.exec_driver_sql("PRAGMA foreign_keys=OFF")
        Base.metadata.drop_all(conn)
        conn.exec_driver_sql("PRAGMA foreign_keys=ON")
        conn.commit()
    Base.metadata.create_all(engine)
    yield


@pytest.fixture(autouse=True)
def empty_outboxes():
    """Fake email/SMS providers: every test starts with no messages."""
    from app.integrations.email import MemoryEmailBackend
    from app.integrations.sms import MemorySmsBackend

    MemoryEmailBackend.outbox.clear()
    MemorySmsBackend.outbox.clear()
    yield


@pytest.fixture
def emails():
    from app.integrations.email import MemoryEmailBackend

    return MemoryEmailBackend.outbox


@pytest.fixture
def sms_outbox():
    from app.integrations.sms import MemorySmsBackend

    return MemorySmsBackend.outbox


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def db():
    """A direct database session, for checking or tweaking rows in tests."""
    session = SessionLocal()
    yield session
    session.close()
