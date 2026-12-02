"""POST /api/ops — every change the app makes (create paper, edit notes, collections, ...) comes through here.

A request carries up to 20 operations. They are applied in one database transaction:
if any fails, none are saved.
"""
import logging

from fastapi import APIRouter, Depends
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from .. import schemas as s
from ..deps import Caller, collection_role, require_user
from ..errors import ApiError, EntitlementError
from ..models import (
    ActivityEvent, Collection, CollectionMember, CollectionPaper, Comment, Folder, Invitation, Paper, PaperNote,
    PaperTag, Profile, Reminder, SavedView, Tag, Task, new_id, utcnow,
)
from ..plans import Entitlements, get_entitlements
from ..storage import delete_pdf

router = APIRouter()
log = logging.getLogger("papertrail.ops")

PAPER_COLS = ["title", "authors", "year", "venue", "abstract", "doi", "url", "status", "priority", "progress", "metadata_source", "assigned_to"]
NOTE_COLS = ["summary", "notes", "takeaways", "questions"]


def _pick(data: dict, cols: list[str]) -> dict:
    return {k: data[k] for k in cols if k in data}


def _dump(m) -> dict:
    """Only the fields the client actually sent, with snake_case keys."""
    return m.model_dump(exclude_unset=True)


def _not_found():
    return ApiError(404, "Not found")


def set_tags(db: Session, uid: str, paper_id: str, names: list[str]) -> None:
    db.execute(delete(PaperTag).where(PaperTag.paper_id == paper_id))
    for name in dict.fromkeys(names):  # dedupe, keep order
        tag = db.scalar(select(Tag).where(Tag.owner_id == uid, Tag.name == name))
        if not tag:
            tag = Tag(owner_id=uid, name=name)
            db.add(tag)
            db.flush()
        db.add(PaperTag(paper_id=paper_id, tag_id=tag.id))


def set_tasks(db: Session, uid: str, paper_id: str, tasks: list[dict]) -> None:
    db.execute(delete(Task).where(Task.paper_id == paper_id))
    db.flush()
    for i, t in enumerate(tasks):
        db.add(Task(id=t["id"] if len(t["id"]) == 36 else new_id(), paper_id=paper_id, owner_id=uid, text=t["text"], done=t["done"], position=i))


def _own_papers(db: Session, uid: str, ids: list[str]) -> list[str]:
    return list(db.scalars(select(Paper.id).where(Paper.id.in_(ids), Paper.owner_id == uid)))


def create_papers(db: Session, uid: str, ent: Entitlements, items: list[s.NewPaper]) -> None:
    if ent.max_papers is not None:
        have = db.scalar(select(func.count()).select_from(Paper).where(Paper.owner_id == uid))
        if have + len(items) > ent.max_papers:
            raise EntitlementError(f"Your plan allows up to {ent.max_papers} papers.")
    for it in items:
        if db.get(Paper, it.id):
            raise ApiError(409, "That paper already exists")
        d = _dump(it.data)
        db.add(Paper(id=it.id, owner_id=uid, **_pick(d, PAPER_COLS)))
        db.add(PaperNote(paper_id=it.id, owner_id=uid, **_pick(d, NOTE_COLS)))
        db.flush()
        if d.get("tags"):
            set_tags(db, uid, it.id, d["tags"])
        if d.get("tasks"):
            set_tasks(db, uid, it.id, d["tasks"])


def apply(c: Caller, name: str, ent: Entitlements, op) -> None:
    db, uid = c.db, c.id
    match op:
        case s.PaperCreate():
            create_papers(db, uid, ent, [s.NewPaper(id=op.id, data=op.data)])
            db.add(ActivityEvent(owner_id=uid, paper_id=op.id, kind="added", message=f"Added “{op.data.title[:200]}”"))

        case s.PaperImport():
            if not ent.bulk_import:
                raise EntitlementError("Bulk import is a Premium feature.")
            create_papers(db, uid, ent, op.items)
            db.add(ActivityEvent(owner_id=uid, kind="import", message=f"Imported {len(op.items)} papers from {op.source.upper()}"))

        case s.PaperUpdate():
            ids = _own_papers(db, uid, op.ids)  # only your own papers can be edited
            d = _dump(op.data)
            pr = _pick(d, PAPER_COLS)
            if pr and ids:
                db.execute(update(Paper).where(Paper.id.in_(ids)).values(**pr, updated_at=utcnow()))
                if d.get("status"):
                    suffix = " — as Read" if d["status"] == "read" else ""
                    db.add_all(ActivityEvent(owner_id=uid, paper_id=i, kind="status", message=f"Changed status to {d['status']}{suffix}") for i in ids)
            nr = _pick(d, NOTE_COLS)
            for i in ids:
                if nr:
                    note = db.get(PaperNote, i) or PaperNote(paper_id=i, owner_id=uid)
                    for k, v in nr.items():
                        setattr(note, k, v)
                    note.updated_at = utcnow()
                    db.add(note)
                if "tags" in d:
                    set_tags(db, uid, i, d["tags"] or [])
                if "tasks" in d:
                    set_tasks(db, uid, i, d["tasks"] or [])

        case s.PaperDelete():
            for p in db.scalars(select(Paper).where(Paper.id.in_(op.ids), Paper.owner_id == uid)):
                if p.pdf_path:
                    delete_pdf(p.pdf_path)
                db.delete(p)

        case s.CollectionUpsert():
            col = db.get(Collection, op.id)
            if col and col.owner_id != uid:
                raise _not_found()
            if not col and ent.max_collections is not None:
                have = db.scalar(select(func.count()).select_from(Collection).where(Collection.owner_id == uid))
                if have >= ent.max_collections:
                    raise EntitlementError(f"Your plan allows up to {ent.max_collections} collections.")
            if op.data.shared and not ent.shared_projects:
                raise EntitlementError("Shared projects are a Premium feature.")
            d = _dump(op.data)
            if d.get("folder_id"):
                f = db.get(Folder, d["folder_id"])
                if not f or f.owner_id != uid:
                    raise ApiError(400, "Folder not found")
            col = col or Collection(id=op.id, owner_id=uid)
            for k, v in d.items():
                setattr(col, k, v)
            col.updated_at = utcnow()
            db.add(col)

        case s.FolderUpsert():
            f = db.get(Folder, op.id)
            if f and f.owner_id != uid:
                raise _not_found()
            f = f or Folder(id=op.id, owner_id=uid)
            f.name, f.color = op.data.name, op.data.color
            db.add(f)

        case s.FolderDelete():
            db.execute(delete(Folder).where(Folder.id == op.id, Folder.owner_id == uid))

        case s.CollectionDelete():
            db.execute(delete(Collection).where(Collection.id == op.id, Collection.owner_id == uid))

        case s.CollectionPapers():
            if collection_role(db, uid, op.id) not in ("owner", "editor"):
                raise _not_found()
            if op.remove:
                db.execute(delete(CollectionPaper).where(CollectionPaper.collection_id == op.id, CollectionPaper.paper_id.in_(op.remove)))
            for pid in _own_papers(db, uid, op.add):  # you can only add papers you own
                if not db.get(CollectionPaper, (op.id, pid)):
                    db.add(CollectionPaper(collection_id=op.id, paper_id=pid))

        case s.ReminderUpsert():
            r = db.get(Reminder, op.id)
            if r and r.owner_id != uid:
                raise _not_found()
            if not r and not ent.custom_reminders:
                raise EntitlementError("Custom reminders are a Premium feature.")
            if op.data.paper_id and not _own_papers(db, uid, [op.data.paper_id]):
                raise _not_found()
            r = r or Reminder(id=op.id, owner_id=uid)
            r.paper_id, r.text, r.due, r.done = op.data.paper_id, op.data.text, op.data.due, op.data.done
            db.add(r)

        case s.ReminderDelete():
            db.execute(delete(Reminder).where(Reminder.id == op.id, Reminder.owner_id == uid))

        case s.CommentCreate():
            if collection_role(db, uid, op.collection_id) is None or not db.get(CollectionPaper, (op.collection_id, op.paper_id)):
                raise _not_found()
            db.add(Comment(id=op.id, paper_id=op.paper_id, collection_id=op.collection_id, author_id=uid,
                           author_name=name or c.email.split("@")[0], body=op.body))

        case s.InviteCreate():
            if not ent.shared_projects:
                raise EntitlementError("Shared projects are a Premium feature.")
            if collection_role(db, uid, op.collection_id) != "owner":
                raise _not_found()
            email = op.email.lower()
            if db.scalar(select(Invitation).where(Invitation.collection_id == op.collection_id, Invitation.email == email)):
                raise ApiError(409, "That person has already been invited")
            db.add(Invitation(collection_id=op.collection_id, email=email, role=op.role, invited_by=uid))

        case s.InviteRespond():
            inv = db.get(Invitation, op.id)
            if not inv or inv.email != c.email.lower() or inv.status != "pending":
                raise ApiError(404, "Invitation not found")
            inv.status = "accepted" if op.accept else "declined"
            if op.accept and not db.get(CollectionMember, (inv.collection_id, uid)):
                db.add(CollectionMember(collection_id=inv.collection_id, user_id=uid, role=inv.role))

        case s.ProfileUpdate():
            prof = db.get(Profile, uid) or Profile(id=uid)
            for k, v in _dump(op.data).items():
                setattr(prof, k, v)
            prof.updated_at = utcnow()
            db.add(prof)

        case s.ViewUpsert():
            if not ent.saved_searches:
                raise EntitlementError("Saved searches are a Premium feature.")
            v = db.get(SavedView, op.id)
            if v and v.owner_id != uid:
                raise _not_found()
            v = v or SavedView(id=op.id, owner_id=uid)
            v.name, v.query, v.filters = op.name, op.query, op.filters
            db.add(v)

        case s.ViewDelete():
            db.execute(delete(SavedView).where(SavedView.id == op.id, SavedView.owner_id == uid))


@router.post("/ops")
def post_ops(body: s.OpsBody, c: Caller = Depends(require_user)):
    _, _, ent = get_entitlements(c.db, c.id)
    prof = c.db.get(Profile, c.id)
    try:
        for op in body.ops:
            apply(c, prof.name if prof else "", ent, op)
            c.db.flush()
        c.db.commit()
    except ApiError:
        c.db.rollback()
        raise
    except Exception:
        c.db.rollback()
        log.exception("ops failed user=%s types=%s", c.id, [o.type for o in body.ops])  # no content logged
        raise ApiError(500, "Couldn't save your change")
    return {"ok": True}
