"""Database tables. They match the table design in the Design report."""
from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def now_utc() -> datetime:
    # Stored as UTC without a timezone, because SQLite and MySQL both drop it.
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    # Both are empty for users made with POST /api/users. Those users cannot sign in.
    email: Mapped[str | None] = mapped_column(String(254), unique=True, nullable=True)
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_utc)

    sessions: Mapped[list["PracticeSession"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class PracticeSession(Base):
    __tablename__ = "sessions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_utc)
    duration_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    target_time_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    # Only the file path is stored here. The video stays on disk, not in MySQL.
    recording_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    readiness: Mapped[float | None] = mapped_column(Float, nullable=True)

    user: Mapped[User] = relationship(back_populates="sessions")
    measurement: Mapped["Measurement | None"] = relationship(
        back_populates="session", cascade="all, delete-orphan", uselist=False
    )
    scores: Mapped[list["Score"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
    feedback: Mapped["Feedback | None"] = relationship(
        back_populates="session", cascade="all, delete-orphan", uselist=False
    )


class Measurement(Base):
    __tablename__ = "measurements"
    session_id: Mapped[int] = mapped_column(ForeignKey("sessions.id"), primary_key=True)
    wpm: Mapped[float | None] = mapped_column(Float, nullable=True)
    pause_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    avg_pause_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    filler_per_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    facing_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)
    posture_stability: Mapped[float | None] = mapped_column(Float, nullable=True)

    session: Mapped[PracticeSession] = relationship(back_populates="measurement")


class Score(Base):
    __tablename__ = "scores"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("sessions.id"), index=True)
    skill: Mapped[str] = mapped_column(String(30))
    grade: Mapped[str] = mapped_column(String(50))
    score: Mapped[float] = mapped_column(Float)
    rules_fired: Mapped[list] = mapped_column(JSON, default=list)

    session: Mapped[PracticeSession] = relationship(back_populates="scores")


class Feedback(Base):
    __tablename__ = "feedback"
    session_id: Mapped[int] = mapped_column(ForeignKey("sessions.id"), primary_key=True)
    summary: Mapped[str] = mapped_column(Text)
    tips: Mapped[list] = mapped_column(JSON, default=list)
    source: Mapped[str] = mapped_column(String(20))  # "gemini" or "template"

    session: Mapped[PracticeSession] = relationship(back_populates="feedback")
