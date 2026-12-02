"""Create the tracking tables (via Alembic) and load sample data.

    python -m app.tracking.seed          # sample departments, users, documents
All sample users have the password  password123
"""
from datetime import date, timedelta

from sqlalchemy import select

from .database import Base, SessionLocal, engine
from .models import Department, Priority, Role, Status, User
from .services import create_user, register_document, transfer_document

PASSWORD = "password123"


def seed() -> None:
    Base.metadata.create_all(engine)  # no-op if `alembic upgrade head` already ran
    with SessionLocal() as db:
        if db.scalar(select(User).limit(1)):
            print("Already seeded; delete tracking.db to start over.")
            return
        depts = {n: Department(name=n, location=loc) for n, loc in [
            ("Registry", "Admin Block, Room 1"), ("Finance", "Admin Block, Room 12"),
            ("Human Resources", "Admin Block, Room 7"), ("Procurement", "Annex, Room 3")]}
        db.add_all(depts.values())
        db.flush()
        admin = create_user(db, name="Ama Mensah", email="admin@kido.org", password=PASSWORD, role=Role.ADMIN,
                            department=depts["Registry"])
        kofi = create_user(db, name="Kofi Asante", email="kofi@kido.org", password=PASSWORD,
                           department=depts["Registry"])
        efua = create_user(db, name="Efua Boateng", email="efua@kido.org", password=PASSWORD,
                           department=depts["Finance"])
        yaw = create_user(db, name="Yaw Owusu", email="yaw@kido.org", password=PASSWORD,
                          department=depts["Human Resources"])
        create_user(db, name="Akosua Darko", email="viewer@kido.org", password=PASSWORD, role=Role.VIEWER,
                    department=depts["Procurement"])

        d1 = register_document(db, title="Purchase request: office chairs", doc_type="Request", created_by=kofi,
                               priority=Priority.HIGH, due_date=date.today() + timedelta(days=7))
        d2 = register_document(db, title="Leave application - Yaw Owusu", doc_type="Application", created_by=kofi,
                               due_date=date.today() + timedelta(days=3))
        register_document(db, title="Annual audit report 2025", doc_type="Report", created_by=admin,
                          priority=Priority.LOW)
        db.commit()
        transfer_document(db, d1, to_user=efua, moved_by=kofi, remarks="For budget approval",
                          new_status=Status.IN_REVIEW)
        transfer_document(db, d2, to_user=yaw, moved_by=kofi, remarks="Please review")
        transfer_document(db, d2, to_user=kofi, moved_by=yaw, remarks="Approved, return to registry",
                          new_status=Status.APPROVED)
        print("Seeded 4 departments, 5 users, 3 documents. Password for all users:", PASSWORD)


if __name__ == "__main__":
    seed()
