"""The database connection.

`engine` is the connection pool. `get_db()` gives each request its own session
(a "conversation" with the database) and always closes it afterwards.
"""

from collections.abc import Iterator

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

settings = get_settings()

engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,  # quietly replace connections the database has dropped
    connect_args={"check_same_thread": False} if settings.is_sqlite else {},
)

if settings.is_sqlite:
    # SQLite ignores foreign keys unless you switch them on for each connection.
    @event.listens_for(engine, "connect")
    def _sqlite_foreign_keys(dbapi_conn, _record) -> None:
        dbapi_conn.execute("PRAGMA foreign_keys=ON")


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """FastAPI dependency: `db: Session = Depends(get_db)` in any endpoint."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def database_is_up() -> bool:
    """Used by /health: can we run the simplest possible query?"""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
