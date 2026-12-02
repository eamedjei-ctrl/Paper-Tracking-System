"""/api/admin/* — for the admin panel. Counts and metadata only, never paper or note text."""
from collections import defaultdict
from datetime import timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func, select

from ..deps import AdminCaller, require_admin
from ..errors import ApiError
from ..models import Admin, ActivityEvent, AdminAudit, Collection, Paper, Profile, Subscription, User, utcnow
from ..schemas import BlockBody
from .workspace import iso

router = APIRouter(prefix="/admin")


def _count(db, model, *where) -> int:
    return db.scalar(select(func.count()).select_from(model).where(*where)) or 0


@router.get("/me")
def me(a: AdminCaller = Depends(require_admin)):
    return {"email": a.email, "role": a.role}


@router.get("/overview")
def overview(a: AdminCaller = Depends(require_admin)):
    db = a.db
    subs = db.execute(select(Subscription.plan, Subscription.status)).all()
    events = list(db.scalars(select(ActivityEvent).order_by(ActivityEvent.at.desc()).limit(50)))
    emails = dict(db.execute(select(User.id, User.email).where(User.id.in_({e.owner_id for e in events}))).all())
    audit = db.scalars(select(AdminAudit).order_by(AdminAudit.at.desc()).limit(50))
    return {
        "totals": {
            "users": _count(db, User),
            "blocked": _count(db, Profile, Profile.blocked_at.is_not(None)),
            "papers": _count(db, Paper),
            "collections": _count(db, Collection),
            "premium": sum(1 for p, st in subs if p == "premium" and st in ("active", "trialing", "past_due")),
            "pastDue": sum(1 for _, st in subs if st == "past_due"),
            "storageBytes": db.scalar(select(func.coalesce(func.sum(Paper.pdf_size), 0))),
        },
        "signups": [iso(d) for d in db.scalars(select(User.created_at).where(User.created_at >= utcnow() - timedelta(days=30)))],
        "events": [{"id": e.id, "user": emails.get(e.owner_id, "unknown"), "userId": e.owner_id, "kind": e.kind, "at": iso(e.at)} for e in events],
        "audit": [{"id": x.id, "admin_id": x.admin_id, "admin_email": x.admin_email, "action": x.action, "target_user_id": x.target_user_id,
                   "target_email": x.target_email, "reason": x.reason, "at": iso(x.at)} for x in audit],
    }


@router.get("/users")
def list_users(page: int = 1, a: AdminCaller = Depends(require_admin)):
    db = a.db
    users = list(db.scalars(select(User).order_by(User.created_at.desc()).offset((max(1, page) - 1) * 200).limit(200)))
    ids = [u.id for u in users]
    prof = {p.id: p for p in db.scalars(select(Profile).where(Profile.id.in_(ids)))}
    sub = {s.user_id: s for s in db.scalars(select(Subscription).where(Subscription.user_id.in_(ids)))}
    admins = set(db.scalars(select(Admin.user_id).where(Admin.user_id.in_(ids))))
    counts = defaultdict(lambda: [0, 0])
    for owner, size in db.execute(select(Paper.owner_id, Paper.pdf_size).where(Paper.owner_id.in_(ids))):
        counts[owner][0] += 1
        counts[owner][1] += size or 0
    out = []
    for u in users:
        p, s, (n, b) = prof.get(u.id), sub.get(u.id), counts.get(u.id, [0, 0])
        out.append({
            "id": u.id, "email": u.email, "name": p.name if p else "", "researchRole": p.role if p else None,
            "joinedAt": iso(u.created_at), "lastSignInAt": iso(u.last_sign_in_at), "confirmed": True,
            "plan": s.plan if s else "standard", "subStatus": s.status if s else "none", "papers": n, "storageBytes": b,
            "blockedAt": iso(p.blocked_at) if p else None, "blockedReason": p.blocked_reason if p else None, "isAdmin": u.id in admins,
        })
    return {"users": out}


@router.post("/users/{user_id}")
def block_user(user_id: str, body: BlockBody, a: AdminCaller = Depends(require_admin)):
    db = a.db
    target = db.get(User, user_id)
    if not target:
        raise ApiError(404, "User not found")
    if user_id == a.id:
        raise ApiError(400, "You can't block your own account")
    if body.action == "block" and not body.reason:
        raise ApiError(400, "Give a reason for blocking")
    if db.get(Admin, user_id) and a.role != "owner":
        raise ApiError(403, "Only the owner can block another admin")
    prof = db.get(Profile, user_id) or Profile(id=user_id)
    if body.action == "block":
        prof.blocked_at, prof.blocked_reason = utcnow(), body.reason
        target.token_version += 1  # signs them out everywhere right away
    else:
        prof.blocked_at = prof.blocked_reason = None
    db.add(prof)
    db.add(AdminAudit(admin_id=a.id, admin_email=a.email, action=body.action, target_user_id=user_id, target_email=target.email, reason=body.reason))
    db.commit()
    return {"ok": True}
