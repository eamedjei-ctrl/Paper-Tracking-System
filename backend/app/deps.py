"""Shared FastAPI dependencies: who is calling, and what they're allowed to see."""
from dataclasses import dataclass

from fastapi import Depends, Header
from sqlalchemy import select
from sqlalchemy.orm import Session

from .database import get_db
from .errors import ApiError
from .models import Admin, Collection, CollectionMember, CollectionPaper, Paper, Profile, User
from .security import read_token


@dataclass
class Caller:
    user: User
    db: Session

    @property
    def id(self) -> str:
        return self.user.id

    @property
    def email(self) -> str:
        return self.user.email


def _signed_in(authorization: str | None, db: Session) -> User:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise ApiError(401, "Not signed in")
    data = read_token(authorization[7:].strip())
    user = db.get(User, data["sub"]) if data else None
    if not user or user.token_version != data.get("v"):
        raise ApiError(401, "Not signed in")
    return user


def require_user(authorization: str | None = Header(default=None), db: Session = Depends(get_db)) -> Caller:
    user = _signed_in(authorization, db)
    prof = db.get(Profile, user.id)
    if prof and prof.blocked_at:
        raise ApiError(403, "This account has been blocked. Contact support if you think this is a mistake.")
    return Caller(user, db)


@dataclass
class AdminCaller(Caller):
    role: str = "admin"


def require_admin(authorization: str | None = Header(default=None), db: Session = Depends(get_db)) -> AdminCaller:
    user = _signed_in(authorization, db)
    row = db.get(Admin, user.id)
    if not row:
        raise ApiError(403, "This account doesn't have admin access")
    return AdminCaller(user, db, row.role)


# ---------- Access rules (these replace Supabase's row-level security) ----------

def collection_role(db: Session, uid: str, collection_id: str) -> str | None:
    """'owner', 'editor', 'viewer', or None if this user can't see the collection."""
    c = db.get(Collection, collection_id)
    if not c:
        return None
    if c.owner_id == uid:
        return "owner"
    if not c.shared:
        return None
    m = db.get(CollectionMember, (collection_id, uid))
    return m.role if m else None


def visible_collection_ids(db: Session, uid: str) -> list[str]:
    own = select(Collection.id).where(Collection.owner_id == uid)
    member = (
        select(CollectionMember.collection_id)
        .join(Collection, Collection.id == CollectionMember.collection_id)
        .where(CollectionMember.user_id == uid, Collection.shared.is_(True))
    )
    return list(db.scalars(own.union(member)))


def visible_paper_ids(db: Session, uid: str, collection_ids: list[str]) -> set[str]:
    own = set(db.scalars(select(Paper.id).where(Paper.owner_id == uid)))
    shared = set(db.scalars(select(CollectionPaper.paper_id).where(CollectionPaper.collection_id.in_(collection_ids)))) if collection_ids else set()
    return own | shared


# ---------- Paper permissions (approve / transfer) ----------
# approve:  an owner or editor of a shared collection containing the paper, or an admin.
#           The paper's own owner can't approve their own paper (unless they are an admin).
# transfer: the paper's current owner, or an admin.
PAPER_ACTIONS = {"approve", "transfer"}


def can_on_paper(db: Session, uid: str, paper: Paper, action: str) -> bool:
    if action not in PAPER_ACTIONS:
        raise ValueError(action)
    if db.get(Admin, uid):
        return True
    if action == "transfer":
        return paper.owner_id == uid
    ids = db.scalars(select(CollectionPaper.collection_id).where(CollectionPaper.paper_id == paper.id))
    return any(collection_role(db, uid, cid) in ("owner", "editor") for cid in ids) and paper.owner_id != uid


@dataclass
class PaperCaller(Caller):
    paper: Paper | None = None


def require_paper_permission(action: str):
    """Dependency factory: Depends(require_paper_permission("approve")) on a route with {paper_id}."""
    def dep(paper_id: str, c: Caller = Depends(require_user)) -> PaperCaller:
        p = c.db.get(Paper, paper_id)
        if not p or (p.owner_id != c.id and p.id not in visible_paper_ids(c.db, c.id, visible_collection_ids(c.db, c.id))
                     and not c.db.get(Admin, c.id)):
            raise ApiError(404, "Paper not found")
        if not can_on_paper(c.db, c.id, p, action):
            raise ApiError(403, f"You don't have permission to {action} this paper")
        return PaperCaller(c.user, c.db, p)
    return dep
