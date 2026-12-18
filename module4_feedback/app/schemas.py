"""Input and output formats.

The input format is the agreement between the modules:
  - "measurements" comes from Module 2 (Listening and Watching)
  - "scores" comes from Module 3 (Scoring)
Any part can be left out (None). The report then says "not measured".
"""
import re
from datetime import datetime, timezone
from typing import Annotated

from pydantic import AfterValidator, BaseModel, Field, field_validator

SKILLS = ["pace", "fillers", "pauses", "eye_contact", "posture"]


def _as_utc(value: datetime) -> datetime:
    """Times are stored as UTC. Mark them as UTC so the output always ends with Z."""
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _clean_name(value: str) -> str:
    value = value.strip()
    if not 1 <= len(value) <= 100:
        raise ValueError("Name must be 1 to 100 characters.")
    return value


def _clean_email(value: str) -> str:
    """Emails are stored in lower case, so "Aina@x.my" and "aina@x.my" are the same account."""
    value = value.strip().lower()
    if len(value) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s.]+(\.[^@\s.]+)+", value):
        raise ValueError("Enter a valid email address.")
    return value


def _check_password(value: str) -> str:
    if not 8 <= len(value) <= 128:
        raise ValueError("Password must be 8 to 128 characters.")
    return value


Name = Annotated[str, AfterValidator(_clean_name)]
Email = Annotated[str, AfterValidator(_clean_email)]


class UserCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)


class UserOut(BaseModel):
    id: int
    name: str


class RegisterIn(BaseModel):
    name: Name
    email: Email
    password: Annotated[str, AfterValidator(_check_password)]


class LoginIn(BaseModel):
    """Not checked here, so every failed sign-in gets the same answer."""
    email: str = Field(max_length=1000)
    password: str = Field(max_length=1000)


class UserUpdate(BaseModel):
    """Fields that are left out do not change. The email can be null, the name cannot."""
    name: Name = ""
    email: Email | None = None


# These never include password_hash.
class AccountOut(BaseModel):
    id: int
    name: str
    email: str | None


class ProfileOut(AccountOut):
    created_at: datetime

    _utc = field_validator("created_at")(_as_utc)


class DemoOut(BaseModel):
    email: str
    password: str


class MeasurementsIn(BaseModel):
    wpm: float | None = Field(default=None, ge=0, le=500)
    pause_count: int | None = Field(default=None, ge=0, le=1000)
    avg_pause_s: float | None = Field(default=None, ge=0, le=60)
    filler_per_min: float | None = Field(default=None, ge=0, le=100)
    facing_ratio: float | None = Field(default=None, ge=0, le=1)
    posture_stability: float | None = Field(default=None, ge=0, le=1)


class SkillScoreIn(BaseModel):
    grade: str = Field(min_length=1, max_length=50)
    score: float = Field(ge=0, le=100)
    rules: list[str] = Field(default_factory=list, max_length=20)


class ScoresIn(BaseModel):
    pace: SkillScoreIn | None = None
    fillers: SkillScoreIn | None = None
    pauses: SkillScoreIn | None = None
    eye_contact: SkillScoreIn | None = None
    posture: SkillScoreIn | None = None
    readiness: float | None = Field(default=None, ge=0, le=100)


class SessionCreate(BaseModel):
    user_id: int
    duration_s: float | None = Field(default=None, ge=0, le=3600)
    target_time_s: float | None = Field(default=None, ge=0, le=3600)
    recording_path: str | None = Field(default=None, max_length=500)
    measurements: MeasurementsIn = Field(default_factory=MeasurementsIn)
    scores: ScoresIn = Field(default_factory=ScoresIn)


class SkillReport(BaseModel):
    skill: str
    label: str
    measured: str
    grade: str | None
    score: float | None
    rules: list[str]
    tip: str
    trend: str | None = None  # change since the first earlier session


class Report(BaseModel):
    session_id: int
    created_at: datetime
    readiness: float | None
    summary: str
    tips_source: str  # "gemini" or "template"
    ai_tips: list[str]  # Gemini tips. Empty when template tips are used.
    skills: list[SkillReport]  # weakest first
    time_note: str | None = None  # finished early, on time or over

    _utc = field_validator("created_at")(_as_utc)


class ProgressPoint(BaseModel):
    session_id: int
    created_at: datetime
    readiness: float | None
    skills: dict[str, float]

    _utc = field_validator("created_at")(_as_utc)


class Progress(BaseModel):
    user_id: int
    sessions: list[ProgressPoint]
    weakest_skill: str | None
    change_in_readiness: float | None
