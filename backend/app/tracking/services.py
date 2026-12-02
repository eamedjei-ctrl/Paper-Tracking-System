"""Business rules: creating users and documents, tracking numbers, transfers, attachments.

Every function takes a Session and leaves committing to the caller, except where noted, so several
steps can share one transaction.
"""
from datetime import date, datetime, timezone
from pathlib import Path
from uuid import uuid4

from sqlalchemy import insert, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..security import check_password, hash_password
from .models import (Attachment, Department, Document, DocumentSequence, Movement, Notification, Priority, Role,
                     Status, User)


class TrackingError(ValueError):
    pass


# ---------- Users ----------

def create_user(db: Session, *, name: str, email: str, password: str, role: Role = Role.STAFF,
                department: Department | None = None) -> User:
    if len(password) < 8:
        raise TrackingError("Password must be at least 8 characters.")
    user = User(name=name, email=email.strip().lower(), password_hash=hash_password(password), role=Role(role),
                department=department)
    db.add(user)
    db.flush()
    return user


def verify_user_password(user: User, password: str) -> bool:
    return check_password(password, user.password_hash)


# ---------- Tracking numbers ----------

def next_tracking_number(db: Session, year: int | None = None) -> str:
    """DOC-<year>-<4-digit sequence>, restarting at 0001 each year. Sequence grows past 9999 if needed.

    Uses an atomic UPDATE ... SET last_value = last_value + 1 so two requests never get the same number.
    """
    year = year or datetime.now(timezone.utc).year
    for _ in range(2):
        res = db.execute(update(DocumentSequence).where(DocumentSequence.year == year)
                         .values(last_value=DocumentSequence.last_value + 1))
        if res.rowcount:
            value = db.scalar(select(DocumentSequence.last_value).where(DocumentSequence.year == year))
            return f"DOC-{year}-{value:04d}"
        try:  # first document of the year
            with db.begin_nested():
                db.execute(insert(DocumentSequence).values(year=year, last_value=1))
            return f"DOC-{year}-0001"
        except IntegrityError:  # someone else inserted it first; loop and increment
            continue
    raise TrackingError("Could not allocate a tracking number.")


# ---------- Documents & movements ----------

def register_document(db: Session, *, title: str, created_by: User, doc_type: str = "", description: str = "",
                      priority: Priority = Priority.NORMAL, due_date: date | None = None,
                      holder: User | None = None, department: Department | None = None,
                      remarks: str = "Document registered") -> Document:
    """Create a document held by `holder` (default: its creator) and log the first movement."""
    holder = holder or created_by
    department = department or holder.department
    doc = Document(tracking_number=next_tracking_number(db), title=title, doc_type=doc_type,
                   description=description, priority=Priority(priority), due_date=due_date,
                   current_holder=holder, current_department=department, created_by=created_by,
                   status=Status.RECEIVED)
    db.add(doc)
    db.flush()
    db.add(Movement(document=doc, to_user=holder, to_department=department, moved_by=created_by, remarks=remarks))
    db.flush()
    return doc


def transfer_document(db: Session, document: Document, *, to_user: User | None = None,
                      to_department: Department | None = None, moved_by: User, remarks: str = "",
                      new_status: Status | None = None) -> Movement:
    """Hand a document to another person and/or department.

    Writes the Movement, updates the document's current holder/department and notifies the recipient
    in one transaction: commits on success, rolls back everything on failure.
    """
    if to_user is None and to_department is None:
        raise TrackingError("Choose a person or a department to send the document to.")
    if moved_by.role == Role.VIEWER:
        raise TrackingError("Viewers cannot transfer documents.")
    if document.status == Status.ARCHIVED:
        raise TrackingError("Archived documents cannot be transferred.")
    if to_user is not None and not to_user.is_active:
        raise TrackingError("That user is inactive.")
    if to_department is None and to_user is not None:
        to_department = to_user.department
    if to_user is not None and to_user.id == document.current_holder_id \
            and (to_department is None or to_department.id == document.current_department_id):
        raise TrackingError("The document is already with that person.")

    try:
        movement = Movement(document=document, from_user_id=document.current_holder_id,
                            from_department_id=document.current_department_id, to_user=to_user,
                            to_department=to_department, moved_by=moved_by, remarks=remarks)
        db.add(movement)
        document.current_holder = to_user
        document.current_department = to_department
        if new_status is not None:
            document.status = Status(new_status)
        if to_user is not None and to_user.id != moved_by.id:
            where = f" ({to_department.name})" if to_department else ""
            db.add(Notification(recipient=to_user, document=document,
                                message=f"{moved_by.name} sent you {document.tracking_number} "
                                        f"\"{document.title}\"{where}."))
        db.commit()
    except Exception:
        db.rollback()
        raise
    return movement


def history(db: Session, document: Document) -> list[Movement]:
    """Every place the paper has been, oldest first."""
    return list(db.scalars(select(Movement).where(Movement.document_id == document.id)
                           .order_by(Movement.moved_at, Movement.id)))


def find_by_tracking_number(db: Session, tracking_number: str) -> Document | None:
    return db.scalar(select(Document).where(Document.tracking_number == tracking_number.strip().upper()))


# ---------- Notifications ----------

def unread_notifications(db: Session, user: User) -> list[Notification]:
    return list(db.scalars(select(Notification).where(Notification.recipient_id == user.id,
                                                      Notification.is_read.is_(False))
                           .order_by(Notification.created_at.desc())))


def mark_read(db: Session, notification: Notification) -> None:
    notification.is_read = True


# ---------- Attachments ----------

ALLOWED_TYPES = {".pdf": "application/pdf", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png"}
MAX_BYTES = 20 * 1024 * 1024


def detect_type(content: bytes) -> str | None:
    """Check the file's first bytes, not just its name, so a renamed .exe is refused."""
    if content.startswith(b"%PDF-"):
        return "application/pdf"
    if content.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    return None


def add_attachment(db: Session, document: Document, *, filename: str, content: bytes, uploaded_by: User,
                   upload_dir: Path) -> Attachment:
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_TYPES:
        raise TrackingError("Only PDF, JPG and PNG scans are allowed.")
    if not content or len(content) > MAX_BYTES:
        raise TrackingError("File is empty or larger than 20 MB.")
    kind = detect_type(content)
    if kind != ALLOWED_TYPES[ext]:
        raise TrackingError("The file's contents do not match its type.")
    rel = f"{document.tracking_number}/{uuid4().hex}{ext}"
    full = (upload_dir / rel)
    full.parent.mkdir(parents=True, exist_ok=True)
    full.write_bytes(content)
    att = Attachment(document=document, file_path=rel, original_name=Path(filename).name[:255], content_type=kind,
                     size_bytes=len(content), uploaded_by=uploaded_by)
    db.add(att)
    db.flush()
    return att
