"""SQLAlchemy engine, session factory, and declarative base."""

from typing import Generator
from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings


class Base(DeclarativeBase):
    """Declarative base for all CircuitProof ORM models."""


def _make_engine():
    settings = get_settings()
    url = settings.database_url
    connect_args = {}
    if url.startswith("sqlite"):
        connect_args = {"check_same_thread": False}
    engine = create_engine(url, connect_args=connect_args, future=True)

    if url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


engine = _make_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a transactional DB session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create tables if not already created (useful for tests & local SQLite)."""
    from app.models import db_models  # noqa: F401
    Base.metadata.create_all(bind=engine)

    # SQLite cannot alter existing tables through create_all. Add the auth
    # columns introduced by migration 0003 for existing local databases.
    if str(engine.url).startswith("sqlite"):
        with engine.begin() as connection:
            columns = {
                row[1]
                for row in connection.exec_driver_sql("PRAGMA table_info(users)").fetchall()
            }
            additions = {
                "phone": "VARCHAR(32)",
                "google_subject": "VARCHAR(255)",
                "auth_provider": "VARCHAR(32)",
                "avatar_url": "VARCHAR(512)",
                "firebase_uid": "VARCHAR(128)",
                "last_login_at": "DATETIME",
                "password_salt": "VARCHAR(64)",
                "password_hash": "VARCHAR(128)",
            }
            for name, column_type in additions.items():
                if name not in columns:
                    connection.exec_driver_sql(
                        f"ALTER TABLE users ADD COLUMN {name} {column_type}"
                    )
