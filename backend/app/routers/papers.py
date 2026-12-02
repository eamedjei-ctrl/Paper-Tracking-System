"""/api/papers/{id}/approve and /transfer — role-checked actions (rules in deps.can_on_paper)."""
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, StringConstraints
from sqlalchemy import select

from ..deps import PaperCaller, require_paper_permission
from ..errors import ApiError
from ..models import ActivityEvent, PaperApproval, User, utcnow

router = APIRouter(prefix="/papers")


class Transfer(BaseModel):
    email: Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, max_length=320)]


@router.post("/{paper_id}/approve")
def approve(c: PaperCaller = Depends(require_paper_permission("approve"))):
    p = c.paper
    row = c.db.get(PaperApproval, p.id) or PaperApproval(paper_id=p.id)
    row.approved_by, row.approved_at = c.id, utcnow()
    c.db.add(row)
    c.db.add(ActivityEvent(owner_id=p.owner_id, paper_id=p.id, kind="approved", message=f"Approved by {c.email}"))
    c.db.commit()
    return {"ok": True, "paperId": p.id, "approvedBy": c.id}


@router.post("/{paper_id}/transfer")
def transfer(body: Transfer, c: PaperCaller = Depends(require_paper_permission("transfer"))):
    p = c.paper
    target = c.db.scalar(select(User).where(User.email == body.email))
    if not target:
        raise ApiError(404, "No account with that email")
    if target.id == p.owner_id:
        raise ApiError(400, "That user already owns this paper")
    old = p.owner_id
    p.owner_id, p.updated_at = target.id, utcnow()
    msg = f"Transferred from {c.email if old == c.id else old} to {target.email}"
    c.db.add_all([ActivityEvent(owner_id=old, paper_id=p.id, kind="transfer", message=msg),
                  ActivityEvent(owner_id=target.id, paper_id=p.id, kind="transfer", message=msg)])
    c.db.commit()
    return {"ok": True, "paperId": p.id, "ownerId": target.id}
