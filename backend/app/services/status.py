"""Status rules: which status a document may move to next.

ALL the rules live in the ONE dictionary below. To allow a new move, add it here; nothing else
needs to change.

    received  -> in_review
    in_review -> approved | rejected
    rejected  -> in_review | archived     (send back for another review, or file it away)
    approved  -> archived
    archived  -> (nothing: archived is final)
"""

from app.core.exceptions import AppError
from app.models.enums import DocumentStatus as S

ALLOWED_TRANSITIONS: dict[S, set[S]] = {
    S.RECEIVED: {S.IN_REVIEW},
    S.IN_REVIEW: {S.APPROVED, S.REJECTED},
    S.REJECTED: {S.IN_REVIEW, S.ARCHIVED},
    S.APPROVED: {S.ARCHIVED},
    S.ARCHIVED: set(),
}


def _label(status: S) -> str:
    return status.value.replace("_", " ").title()  # "in_review" -> "In Review"


def check_transition(current: S, new: S) -> None:
    """Raise a 400 error if a document may not go from `current` to `new`."""
    if new not in ALLOWED_TRANSITIONS[S(current)]:
        raise AppError(
            f"Cannot change status from {_label(S(current))} to {_label(S(new))}",
            code="invalid_status_transition",
            details={
                "from": S(current).value,
                "to": S(new).value,
                "allowed": sorted(s.value for s in ALLOWED_TRANSITIONS[S(current)]),
            },
        )
