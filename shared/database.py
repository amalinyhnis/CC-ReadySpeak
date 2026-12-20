"""Shared database setup for all ReadyTalk modules.

Every module imports `Base`, `engine`, `SessionLocal` and `get_db` from here,
so all modules use the same database.

Set DATABASE_URL to use MySQL, for example:
    mysql+pymysql://USER:PASSWORD@localhost:3306/readytalk
Without it, a local SQLite file (readytalk.db in the project root) is used.
"""
import os
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

ROOT_DIR = Path(__file__).resolve().parent.parent

DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{ROOT_DIR / 'readytalk.db'}")

_connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=_connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    """FastAPI dependency: one database session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
