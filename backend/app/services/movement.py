"""Transfers: send a document to someone, and let them acknowledge, reject, or the sender cancel.

THE GOLDEN RULE: the document's holder changes ONLY when the recipient ACKNOWLEDGES.
Sending it does not change the holder; it only creates a "pending" movement.

HOW THE "ALL OR NOTHING" TRANSACTION WORKS
-------------------------------------------
A transaction is a group of database changes that are saved together or not at all.
SQLAlchemy starts one automatically at the first change in a request. In transfer():
    a) add the Movement row           (db.add + flush: sent to the database, NOT yet saved)
    b) set document.pending_movement_id
    c) add the AuditLog row
    d) db.commit()   <- only here do all three become permanent, in one go
If anything raises an error before (d), we call db.rollback(), which throws away a), b) and c).
The database then looks exactly as if nothing had happened: no half-finished transfer.
Notifications are sent only AFTER the commit, so nobody is told about a transfer that failed.
"""

import uuid
from collections.abc import Callable
from datetime import datetime

from sqlalchemy.orm import Session

from app.core.exceptions import AppError, Conflict, Forbidden, NotFound
from app.core.permissions import has_role
from app.core.tenancy import Tenant
from app.db.base import utcnow
from app.db.timeutil import as_utc
from app.models.document import Document
from app.models.enums import DocumentStatus, MovementStatus, UserRole
from app.models.movement import Movement
from app.models.user import User
from app.repositories.document import DocumentRepository
from app.repositories.movement import MovementRepository
from app.repositories.user import UserRepository
from app.schemas.movement import MovementOut, RejectRequest, TransferRequest
from app.services import audit
from app.services.notifications import Notice, notify


def humanize(seconds: int | None) -> str | None:
    """3725 -> "1h 2m"; 50 -> "50s"; 200000 -> "2d 7h 33m"."""
    if seconds is None:
        return None
    days, rest = divmod(max(seconds, 0), 86400)
    hours, rest = divmod(rest, 3600)
    minutes, secs = divmod(rest, 60)
    if not (days or hours or minutes):
        return f"{secs}s"
    parts = [f"{days}d"] if days else []
    if hours or days:
        parts.append(f"{hours}h")
    parts.append(f"{minutes}m")
    return " ".join(parts)


def _seconds(start: datetime, end: datetime) -> int:
    return int((as_utc(end) - as_utc(start)).total_seconds())


class MovementService:
    def __init__(self, db: Session, tenant: Tenant):
        self.db = db
        self.tenant = tenant
        self.movements = MovementRepository(db, tenant)
        self.documents = DocumentRepository(db, tenant)
        self.users = UserRepository(db, tenant)

    # ---------- helpers ----------
    def _audit(self, actor: User, action: str, mv: Movement, doc: Document, details: dict | None = None) -> None:
        audit.log_action(
            self.db,
            organization_id=self.tenant.organization_id,
            user_id=actor.id,
            action=action,
            entity_type="movement",
            entity_id=mv.id,
            details=audit.jsonable(
                {
                    "document_id": doc.id,
                    "tracking_number": doc.tracking_number,
                    "from_user_id": mv.from_user_id,
                    "to_user_id": mv.to_user_id,
                    **(details or {}),
                }
            ),
        )

    def _in_one_transaction(self, work: Callable[[], None]) -> None:
        """Run `work`, then commit. If ANYTHING fails, roll back so nothing is saved."""
        try:
            work()
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

    def _load_for_action(self, actor: User, movement_id: uuid.UUID) -> tuple[Movement, Document]:
        """The movement + its document, or 404 if either is outside what this user may see."""
        mv = self.movements.get_or_404(movement_id)  # other organization -> 404
        try:
            doc = self.documents.get_visible_or_404(actor, mv.document_id)
        except NotFound:
            raise NotFound(self.movements.not_found_message) from None
        return mv, doc

    @staticmethod
    def _must_be_pending(mv: Movement) -> None:
        if mv.status != MovementStatus.PENDING:
            raise Conflict(f"This transfer is already {MovementStatus(mv.status).value}", code="transfer_not_pending")

    def _notify(self, user_id: uuid.UUID, type_: str, title: str, message: str, doc: Document) -> None:
        notice = Notice(self.tenant.organization_id, user_id, type_, title, message, f"/documents/{doc.id}")
        notify(self.db, notice)

    # ---------- transfer ----------
    def transfer(self, actor: User, document_id: uuid.UUID, data: TransferRequest) -> Movement:
        doc = self.documents.get_visible_or_404(actor, document_id)
        if not (has_role(actor, UserRole.ADMIN) or actor.id == doc.current_holder_id):
            raise Forbidden("Only the current holder or an admin can transfer this document")
        if doc.status == DocumentStatus.ARCHIVED:
            raise Conflict("Archived documents can't be transferred", code="document_archived")
        if doc.pending_movement_id is not None:
            raise Conflict(
                "This document already has a transfer waiting to be acknowledged. Cancel it first.",
                code="transfer_pending",
            )
        recipient = self.users.get_or_404(data.to_user_id)  # another organization's user -> 404
        if recipient.id == doc.current_holder_id:
            raise AppError("This person already holds the document", code="recipient_is_holder")
        if not recipient.is_active:
            raise AppError("This person's account is deactivated", code="recipient_inactive")

        mv = Movement(
            document_id=doc.id,
            from_user_id=doc.current_holder_id,
            to_user_id=recipient.id,
            from_department_id=doc.current_department_id,
            to_department_id=recipient.department_id,  # the recipient's department, automatically
            remarks=data.remarks,
            moved_by=actor.id,
            new_due_date=data.due_date,
        )

        def work() -> None:
            self.movements.add(mv)  # a) the movement (pending)
            doc.pending_movement_id = mv.id  # b) mark the document as "on its way"
            self.db.flush()
            self._audit(actor, "movement.transferred", mv, doc, {"remarks": data.remarks})  # c) audit

        self._in_one_transaction(work)
        self._notify(
            recipient.id,
            "transfer_received",
            "Document sent to you",
            f"{actor.full_name} sent you {doc.title} ({doc.tracking_number})",
            doc,
        )
        return mv

    # ---------- acknowledge / reject / cancel ----------
    def acknowledge(self, actor: User, movement_id: uuid.UUID) -> Movement:
        mv, doc = self._load_for_action(actor, movement_id)
        if actor.id != mv.to_user_id:
            raise Forbidden("Only the person this document was sent to can acknowledge it")
        self._must_be_pending(mv)

        def work() -> None:
            now = utcnow()
            mv.status = MovementStatus.ACKNOWLEDGED
            mv.acknowledged_at = now
            mv.acknowledged_by = actor.id
            # THE moment the holder changes:
            doc.current_holder_id = mv.to_user_id
            doc.current_department_id = mv.to_department_id
            doc.last_moved_at = now
            doc.pending_movement_id = None
            if mv.new_due_date is not None:
                doc.due_date = mv.new_due_date
            self._audit(actor, "movement.acknowledged", mv, doc)

        self._in_one_transaction(work)
        self._notify(
            mv.moved_by,
            "transfer_acknowledged",
            "Receipt confirmed",
            f"{actor.full_name} confirmed receipt of {doc.tracking_number}",
            doc,
        )
        return mv

    def reject(self, actor: User, movement_id: uuid.UUID, data: RejectRequest) -> Movement:
        mv, doc = self._load_for_action(actor, movement_id)
        if actor.id != mv.to_user_id:
            raise Forbidden("Only the person this document was sent to can reject it")
        self._must_be_pending(mv)

        def work() -> None:
            mv.status = MovementStatus.REJECTED
            mv.rejection_reason = data.reason
            mv.closed_at = utcnow()
            doc.pending_movement_id = None  # holder stays the same
            self._audit(actor, "movement.rejected", mv, doc, {"reason": data.reason})

        self._in_one_transaction(work)
        self._notify(
            mv.moved_by,
            "transfer_rejected",
            "Transfer rejected",
            f"{actor.full_name} rejected {doc.tracking_number}: {data.reason}",
            doc,
        )
        return mv

    def cancel(self, actor: User, movement_id: uuid.UUID) -> Movement:
        mv, doc = self._load_for_action(actor, movement_id)
        if not (has_role(actor, UserRole.ADMIN) or actor.id in (mv.moved_by, mv.from_user_id)):
            raise Forbidden("Only the sender or an admin can cancel this transfer")
        self._must_be_pending(mv)

        def work() -> None:
            mv.status = MovementStatus.CANCELLED
            mv.closed_at = utcnow()
            doc.pending_movement_id = None
            self._audit(actor, "movement.cancelled", mv, doc)

        self._in_one_transaction(work)
        self._notify(
            mv.to_user_id,
            "transfer_cancelled",
            "Transfer cancelled",
            f"{actor.full_name} cancelled sending {doc.tracking_number} to you",
            doc,
        )
        return mv

    # ---------- reading ----------
    def history(self, actor: User, document_id: uuid.UUID) -> list[MovementOut]:
        doc = self.documents.get_visible_or_404(actor, document_id)
        return self.to_out(self.movements.history(doc.id))

    def get(self, actor: User, movement_id: uuid.UUID) -> MovementOut:
        mv, _ = self._load_for_action(actor, movement_id)
        return self.to_out([mv])[0]

    def pending_for_me(self, actor: User, page: int, size: int):
        items, total = self.movements.pending_for(actor, page, size)
        return self.to_out(items), total

    def sent_by_me(self, actor: User, page: int, size: int):
        items, total = self.movements.sent_by(actor, page, size)
        return self.to_out(items), total

    def to_out(self, movements: list[Movement]) -> list[MovementOut]:
        """Add names and time calculations. For time_held to be right, pass a document's
        whole history (as history() does); for single pending movements it's simply empty."""
        users = self.movements.user_names(
            {u for m in movements for u in (m.from_user_id, m.to_user_id, m.moved_by, m.acknowledged_by)}
        )
        depts = self.movements.department_names(
            {d for m in movements for d in (m.from_department_id, m.to_department_id)}
        )
        docs = self.movements.documents({m.document_id for m in movements}) if movements else {}
        now = utcnow()

        # For time_held: the acknowledged hand-overs of each document, in order.
        acked_by_doc: dict[uuid.UUID, list[Movement]] = {}
        for m in sorted(movements, key=lambda m: as_utc(m.acknowledged_at) if m.acknowledged_at else now):
            if m.status == MovementStatus.ACKNOWLEDGED:
                acked_by_doc.setdefault(m.document_id, []).append(m)

        out = []
        for m in movements:
            to_ack = held = None
            current = False
            if m.status == MovementStatus.ACKNOWLEDGED and m.acknowledged_at:
                to_ack = _seconds(m.moved_at, m.acknowledged_at)
                chain = acked_by_doc[m.document_id]
                i = chain.index(m)
                if i + 1 < len(chain):  # someone else took it over later
                    held = _seconds(m.acknowledged_at, chain[i + 1].acknowledged_at)
                else:  # still with this person (if they are still the holder)
                    doc = docs.get(m.document_id)
                    current = doc is not None and doc.current_holder_id == m.to_user_id
                    held = _seconds(m.acknowledged_at, now)
            doc = docs.get(m.document_id)
            out.append(
                MovementOut(
                    id=m.id,
                    document_id=m.document_id,
                    document_tracking_number=doc.tracking_number if doc else "",
                    document_title=doc.title if doc else "",
                    status=m.status,
                    from_user_id=m.from_user_id,
                    from_user_name=users.get(m.from_user_id),
                    to_user_id=m.to_user_id,
                    to_user_name=users.get(m.to_user_id),
                    from_department_id=m.from_department_id,
                    from_department_name=depts.get(m.from_department_id),
                    to_department_id=m.to_department_id,
                    to_department_name=depts.get(m.to_department_id),
                    moved_by=m.moved_by,
                    moved_by_name=users.get(m.moved_by),
                    moved_at=m.moved_at,
                    remarks=m.remarks,
                    new_due_date=m.new_due_date,
                    acknowledged_at=m.acknowledged_at,
                    acknowledged_by=m.acknowledged_by,
                    acknowledged_by_name=users.get(m.acknowledged_by),
                    rejection_reason=m.rejection_reason,
                    closed_at=m.closed_at,
                    time_to_acknowledge_seconds=to_ack,
                    time_to_acknowledge=humanize(to_ack),
                    time_held_seconds=held,
                    time_held=humanize(held),
                    is_current_holding=current,
                )
            )
        return out
