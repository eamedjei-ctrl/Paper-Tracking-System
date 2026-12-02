"""Tracking numbers under real concurrency, against PostgreSQL (SQLite can't test row locks).

Many threads create documents for the same organization AT THE SAME TIME, starting from an
empty counter (so they also race to create this year's counter row). Every number must be
different, with no gaps.

Uses a throwaway schema inside your local database and deletes it afterwards.
Skipped automatically if PostgreSQL isn't reachable. Point it elsewhere with
TEST_POSTGRES_URL=postgresql+psycopg://user@host:5432/dbname
"""

import os
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.models.document import Document
from app.models.organization import Organization
from app.models.user import User
from app.services import tracking

PG_URL = os.environ.get("TEST_POSTGRES_URL", "postgresql+psycopg://localhost:5432/paper_tracker")
THREADS = 12
DOCS_PER_THREAD = 5


@pytest.fixture
def pg_session_factory():
    schema = f"test_concurrency_{uuid.uuid4().hex[:8]}"
    admin_engine = create_engine(PG_URL, connect_args={"connect_timeout": 3})
    try:
        with admin_engine.begin() as conn:
            conn.execute(text(f'CREATE SCHEMA "{schema}"'))
    except Exception as e:  # no PostgreSQL here: skip rather than fail
        admin_engine.dispose()
        pytest.skip(f"PostgreSQL not available: {e.__class__.__name__}")

    # Every connection of this engine works inside the throwaway schema.
    engine = create_engine(PG_URL, pool_size=THREADS + 2, connect_args={"options": f"-csearch_path={schema}"})
    Base.metadata.create_all(engine)
    try:
        yield sessionmaker(bind=engine, expire_on_commit=False)
    finally:
        engine.dispose()
        with admin_engine.begin() as conn:
            conn.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin_engine.dispose()


def test_concurrent_documents_never_share_a_tracking_number(pg_session_factory):
    Session = pg_session_factory
    with Session() as s:
        org = Organization(name="Race Org", slug=f"race-{uuid.uuid4().hex[:6]}", tracking_prefix="RACE")
        s.add(org)
        s.flush()
        user = User(organization_id=org.id, full_name="Racer", email=f"{uuid.uuid4().hex}@x.com", hashed_password="x")
        s.add(user)
        s.commit()
        org_id, user_id = org.id, user.id

    start = threading.Barrier(THREADS)  # release all threads at the same moment

    def worker(_: int) -> list[str]:
        numbers = []
        start.wait()
        for _ in range(DOCS_PER_THREAD):
            with Session() as s:
                organization = s.get(Organization, org_id)
                number = tracking.next_tracking_number(s, organization)
                time.sleep(0.005)  # hold the lock a moment, to give other threads a chance to collide
                s.add(Document(organization_id=org_id, tracking_number=number, title="t", created_by=user_id))
                s.commit()  # an IntegrityError here would mean a duplicate number
                numbers.append(number)
        return numbers

    with ThreadPoolExecutor(THREADS) as pool:
        results = [n for chunk in pool.map(worker, range(THREADS)) for n in chunk]

    total = THREADS * DOCS_PER_THREAD
    year = tracking.current_year(Organization(timezone="Africa/Accra"))
    assert len(results) == len(set(results)) == total  # no duplicates
    assert sorted(results) == [f"RACE-{year}-{i:04d}" for i in range(1, total + 1)]  # no gaps


def test_unique_constraint_is_a_safety_net(pg_session_factory):
    Session = pg_session_factory
    with Session() as s:
        org = Organization(name="Net Org", slug=f"net-{uuid.uuid4().hex[:6]}", tracking_prefix="NET")
        s.add(org)
        s.flush()
        user = User(organization_id=org.id, full_name="U", email=f"{uuid.uuid4().hex}@x.com", hashed_password="x")
        s.add(user)
        s.flush()
        for _ in range(2):
            s.add(Document(organization_id=org.id, tracking_number="NET-2026-0001", title="t", created_by=user.id))
        with pytest.raises(IntegrityError):
            s.commit()
