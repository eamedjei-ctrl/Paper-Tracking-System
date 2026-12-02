"""Admin commands.   python -m app.cli make-admin you@example.com [--owner]"""
import sys

from sqlalchemy import select

from . import models  # noqa: F401
from .database import Base, SessionLocal, engine
from .models import Admin, User


def make_admin(email: str, role: str) -> None:
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email.lower()))
        if not user:
            sys.exit(f"No account for {email}. Sign up in the app first.")
        row = db.get(Admin, user.id) or Admin(user_id=user.id)
        row.role = role
        db.add(row)
        db.commit()
        print(f"{email} is now an {role}.")


if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) >= 2 and args[0] == "make-admin":
        make_admin(args[1], "owner" if "--owner" in args else "admin")
    else:
        sys.exit(__doc__)
