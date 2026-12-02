"""Physical document tracking (KIDO): departments, staff, documents and their movement history.

Kept in its own database (TRACKING_DATABASE_URL) with its own SQLAlchemy Base, so it does not
clash with the research-paper tables in app/models.py (which also has a `users` table).
"""
