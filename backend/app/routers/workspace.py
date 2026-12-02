"""GET /api/workspace — everything the app needs on load, shaped like the frontend's Workspace type."""
from collections import defaultdict
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import or_, select

from ..deps import Caller, require_user, visible_collection_ids, visible_paper_ids
from ..models import (
    ActivityEvent, Collection, CollectionMember, CollectionPaper, Comment, Folder, Invitation, Paper, PaperNote,
    PaperTag, Profile, Reminder, SavedView, Tag, Task, utcnow,
)
from ..plans import get_entitlements

router = APIRouter()


def iso(d: datetime | None) -> str | None:
    if d is None:
        return None
    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).isoformat()


@router.get("/workspace")
def get_workspace(c: Caller = Depends(require_user)):
    db, uid, email = c.db, c.id, c.email
    prof = db.get(Profile, uid) or Profile(id=uid)
    prof.last_seen_at = utcnow()
    db.add(prof)
    db.commit()
    plan, status, _ = get_entitlements(db, uid)

    col_ids = visible_collection_ids(db, uid)
    paper_ids = visible_paper_ids(db, uid, col_ids)
    papers = list(db.scalars(select(Paper).where(Paper.id.in_(paper_ids)).order_by(Paper.created_at.desc())))
    notes = {n.paper_id: n for n in db.scalars(select(PaperNote).where(PaperNote.owner_id == uid))}  # only your own notes
    tasks = defaultdict(list)
    for t in db.scalars(select(Task).where(Task.owner_id == uid).order_by(Task.position)):
        tasks[t.paper_id].append({"id": t.id, "text": t.text, "done": t.done})
    tags = defaultdict(list)
    for pid, name in db.execute(select(PaperTag.paper_id, Tag.name).join(Tag, Tag.id == PaperTag.tag_id).where(PaperTag.paper_id.in_(paper_ids))):
        tags[pid].append(name)
    cols = list(db.scalars(select(Collection).where(Collection.id.in_(col_ids)).order_by(Collection.created_at)))
    cps = defaultdict(list)
    for cp in db.scalars(select(CollectionPaper).where(CollectionPaper.collection_id.in_(col_ids)).order_by(CollectionPaper.position)):
        cps[cp.collection_id].append(cp.paper_id)
    members = list(db.scalars(select(CollectionMember).where(CollectionMember.collection_id.in_(col_ids))))
    owned = [x.id for x in cols if x.owner_id == uid]
    invites = list(db.scalars(select(Invitation).where(or_(Invitation.email == email, Invitation.collection_id.in_(owned)))))
    inv_cols = {x.id: x.name for x in db.scalars(select(Collection).where(Collection.id.in_({i.collection_id for i in invites})))}

    def paper(p: Paper):
        n = notes.get(p.id) if p.owner_id == uid else None  # collaborators never get notes
        return {
            "id": p.id, "title": p.title, "authors": p.authors, "year": p.year, "venue": p.venue, "abstract": p.abstract,
            "doi": p.doi, "url": p.url, "tags": tags.get(p.id, []), "status": p.status, "priority": p.priority, "progress": p.progress,
            "summary": n.summary if n else "", "notes": n.notes if n else "",
            "takeaways": n.takeaways if n else [], "questions": n.questions if n else [],
            "tasks": tasks.get(p.id, []) if p.owner_id == uid else [],
            "pdf": {"name": p.pdf_name, "size": p.pdf_size, "path": p.pdf_path} if p.pdf_path and p.owner_id == uid else None,
            "metadataSource": p.metadata_source, "addedAt": iso(p.created_at), "updatedAt": iso(p.updated_at), "assignedTo": p.assigned_to,
        }

    ws = {
        "profile": {
            "name": prof.name or "", "role": prof.role, "interests": prof.interests or [], "onboarded": bool(prof.onboarded),
            "weeklyGoal": prof.weekly_goal or 3, "theme": prof.theme or "light", "reduceMotion": bool(prof.reduce_motion),
            "notifyReminders": prof.notify_reminders is not False, "notifyComments": prof.notify_comments is not False,
        },
        "plan": plan, "subscriptionStatus": status,
        "papers": [paper(p) for p in papers],
        "collections": [{
            "id": x.id, "name": x.name, "description": x.description, "color": x.color, "goal": x.goal, "shared": x.shared,
            "createdAt": iso(x.created_at), "folderId": x.folder_id if x.owner_id == uid else None, "paperIds": cps.get(x.id, []),
        } for x in cols],
        "folders": [{"id": f.id, "name": f.name, "color": f.color, "createdAt": iso(f.created_at)}
                    for f in db.scalars(select(Folder).where(Folder.owner_id == uid).order_by(Folder.created_at))],
        "members": {},
        "comments": [{"id": m.id, "paperId": m.paper_id, "author": m.author_name or "Member", "body": m.body, "createdAt": iso(m.created_at)}
                     for m in db.scalars(select(Comment).where(Comment.collection_id.in_(col_ids)).order_by(Comment.created_at))],
        "activity": [{"id": a.id, "paperId": a.paper_id, "kind": a.kind, "message": a.message, "at": iso(a.at)}
                     for a in db.scalars(select(ActivityEvent).where(ActivityEvent.owner_id == uid).order_by(ActivityEvent.at.desc()).limit(500))],
        "reminders": [{"id": r.id, "paperId": r.paper_id, "text": r.text, "due": iso(r.due), "done": r.done}
                      for r in db.scalars(select(Reminder).where(Reminder.owner_id == uid))],
        "savedViews": [{"id": v.id, "name": v.name, "query": v.query, "filters": v.filters}
                       for v in db.scalars(select(SavedView).where(SavedView.owner_id == uid))],
        "invitations": [{"id": i.id, "collectionName": inv_cols.get(i.collection_id, "Shared project"), "from": "A collaborator", "status": i.status}
                        for i in invites if i.email == email],
    }

    for col in (x for x in cols if x.shared):
        m = [{"email": email if x.user_id == uid else "member", "name": "You" if x.user_id == uid else f"Member ({x.role})",
              "role": x.role, "status": "active"} for x in members if x.collection_id == col.id]
        if col.owner_id == uid and not any(x["role"] == "owner" for x in m):
            m.insert(0, {"email": email, "name": "You", "role": "owner", "status": "active"})
        m += [{"email": i.email, "name": i.email.split("@")[0], "role": i.role, "status": "invited"}
              for i in invites if i.collection_id == col.id and i.status == "pending"]
        ws["members"][col.id] = m

    return {"workspace": ws, "email": email}
