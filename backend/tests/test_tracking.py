"""Tracking numbers, transfers/movement history, notifications, attachments.   pytest -q"""
from datetime import datetime, timezone

import pytest
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.tracking.database import Base, make_engine
from app.tracking.models import Department, Document, Movement, Notification, Role, Status
from app.tracking.services import (TrackingError, add_attachment, create_user, find_by_tracking_number, history,
                                   next_tracking_number, register_document, transfer_document, unread_notifications,
                                   verify_user_password)


@pytest.fixture
def db(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path / 't.db'}")
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)()
    yield s
    s.close()
    engine.dispose()


@pytest.fixture
def org(db):
    reg, fin = Department(name="Registry", location="Room 1"), Department(name="Finance", location="Room 2")
    db.add_all([reg, fin])
    a = create_user(db, name="Ann", email="Ann@x.org", password="secret123", department=reg)
    b = create_user(db, name="Ben", email="ben@x.org", password="secret123", department=fin)
    v = create_user(db, name="Vic", email="vic@x.org", password="secret123", role=Role.VIEWER, department=reg)
    db.commit()
    return reg, fin, a, b, v


# ---------- tracking numbers ----------

def test_tracking_numbers_are_sequential_per_year(db):
    assert next_tracking_number(db, 2026) == "DOC-2026-0001"
    assert next_tracking_number(db, 2026) == "DOC-2026-0002"
    assert next_tracking_number(db, 2027) == "DOC-2027-0001"  # restarts each year
    assert next_tracking_number(db, 2026) == "DOC-2026-0003"


def test_tracking_number_defaults_to_current_year_and_grows_past_9999(db):
    year = datetime.now(timezone.utc).year
    assert next_tracking_number(db) == f"DOC-{year}-0001"
    from app.tracking.models import DocumentSequence
    db.get(DocumentSequence, year).last_value = 9999
    db.flush()
    assert next_tracking_number(db) == f"DOC-{year}-10000"


def test_registered_documents_get_unique_numbers_and_first_movement(db, org):
    reg, _, a, *_ = org
    d1 = register_document(db, title="One", created_by=a)
    d2 = register_document(db, title="Two", created_by=a)
    db.commit()
    assert d1.tracking_number != d2.tracking_number
    assert d1.current_holder is a and d1.current_department is reg and d1.status == Status.RECEIVED
    [m] = history(db, d1)
    assert m.from_user_id is None and m.to_user_id == a.id
    assert find_by_tracking_number(db, d2.tracking_number.lower()) is d2


def test_tracking_number_is_unique_in_database(db, org):
    from sqlalchemy.exc import IntegrityError
    *_, a, _b, _v = org
    d = register_document(db, title="One", created_by=a)
    db.commit()
    db.add(Document(tracking_number=d.tracking_number, title="Dup"))
    with pytest.raises(IntegrityError):
        db.commit()


# ---------- transfers ----------

def test_transfer_moves_document_logs_history_and_notifies(db, org):
    reg, fin, a, b, _ = org
    doc = register_document(db, title="Budget", created_by=a)
    db.commit()
    transfer_document(db, doc, to_user=b, moved_by=a, remarks="Please approve", new_status=Status.IN_REVIEW)

    db.refresh(doc)
    assert doc.current_holder_id == b.id and doc.current_department_id == fin.id
    assert doc.status == Status.IN_REVIEW
    first, second = history(db, doc)
    assert (second.from_user_id, second.from_department_id) == (a.id, reg.id)
    assert (second.to_user_id, second.to_department_id) == (b.id, fin.id)
    assert second.remarks == "Please approve" and second.moved_by_id == a.id

    [n] = unread_notifications(db, b)
    assert n.document_id == doc.id and doc.tracking_number in n.message
    assert unread_notifications(db, a) == []

    transfer_document(db, doc, to_user=a, moved_by=b, remarks="Approved", new_status=Status.APPROVED)
    trail = [(m.from_user_id, m.to_user_id) for m in history(db, doc)]
    assert trail == [(None, a.id), (a.id, b.id), (b.id, a.id)]


def test_transfer_to_department_only(db, org):
    reg, fin, a, *_ = org
    doc = register_document(db, title="Memo", created_by=a)
    db.commit()
    transfer_document(db, doc, to_department=fin, moved_by=a)
    assert doc.current_holder_id is None and doc.current_department_id == fin.id
    assert db.scalar(select(Notification)) is None


@pytest.mark.parametrize("case", ["nowhere", "viewer", "archived", "same"])
def test_invalid_transfers_change_nothing(db, org, case):
    _, _, a, b, v = org
    doc = register_document(db, title="X", created_by=a)
    db.commit()
    kwargs = dict(to_user=b, moved_by=a)
    if case == "nowhere":
        kwargs = dict(moved_by=a)
    elif case == "viewer":
        kwargs["moved_by"] = v
    elif case == "archived":
        doc.status = Status.ARCHIVED
        db.commit()
    elif case == "same":
        kwargs["to_user"] = a
    with pytest.raises(TrackingError):
        transfer_document(db, doc, **kwargs)
    assert doc.current_holder_id == a.id
    assert db.query(Movement).count() == 1 and db.query(Notification).count() == 0


def test_transfer_is_atomic_when_the_write_fails(db, org, monkeypatch):
    _, _, a, b, _ = org
    doc = register_document(db, title="X", created_by=a)
    db.commit()

    def boom():
        raise RuntimeError("disk full")
    monkeypatch.setattr(db, "commit", boom)
    with pytest.raises(RuntimeError):
        transfer_document(db, doc, to_user=b, moved_by=a)
    monkeypatch.undo()
    db.expire_all()
    assert db.get(Document, doc.id).current_holder_id == a.id
    assert db.query(Movement).count() == 1 and db.query(Notification).count() == 0


# ---------- users & attachments ----------

def test_passwords_are_hashed(db, org):
    a = org[2]
    assert a.email == "ann@x.org"
    assert a.password_hash != "secret123" and a.password_hash.startswith("$2")
    assert verify_user_password(a, "secret123") and not verify_user_password(a, "wrong")


def test_attachments_accept_pdf_and_images_only(db, org, tmp_path):
    a = org[2]
    doc = register_document(db, title="Scan", created_by=a)
    att = add_attachment(db, doc, filename="scan.PDF", content=b"%PDF-1.7 ...", uploaded_by=a, upload_dir=tmp_path)
    assert att.content_type == "application/pdf" and (tmp_path / att.file_path).read_bytes().startswith(b"%PDF")
    add_attachment(db, doc, filename="p.png", content=b"\x89PNG\r\n\x1a\n...", uploaded_by=a, upload_dir=tmp_path)
    for name, content in [("x.exe", b"MZ"), ("fake.pdf", b"MZ not a pdf"), ("photo.jpg", b"%PDF-1.7")]:
        with pytest.raises(TrackingError):
            add_attachment(db, doc, filename=name, content=content, uploaded_by=a, upload_dir=tmp_path)
    assert len(doc.attachments) == 2
