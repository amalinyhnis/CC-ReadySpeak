"""ReadyTalk Module 4: Feedback and Progress (FastAPI backend)."""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import auth, config, feedback, models, schemas
from .database import Base, engine, get_db

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
SHARED_DIR = Path(__file__).resolve().parent.parent.parent / "shared"
MODULE2_STATIC_DIR = Path(__file__).resolve().parent.parent.parent / "module2_analysis" / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    config.RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)
    yield


app = FastAPI(title="ReadyTalk Module 4: Feedback and Progress", lifespan=lifespan)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    """FastAPI's normal 422 answer repeats the input, which could be a password. Leave it out."""
    detail = [{"type": e["type"], "loc": e["loc"], "msg": e["msg"].removeprefix("Value error, ")}
              for e in exc.errors()]
    return JSONResponse({"detail": detail}, status_code=422)


# ---------- helpers ----------

def measured_text(skill: str, m: models.Measurement | None) -> str:
    """Short text for the measured value, shown beside each score."""
    if m is None:
        return "not measured"
    if skill == "pace" and m.wpm is not None:
        return f"{m.wpm:.0f} wpm"
    if skill == "fillers" and m.filler_per_min is not None:
        return f"{m.filler_per_min:.1f} filler words per minute"
    if skill == "pauses" and m.pause_count is not None:
        avg = f", average {m.avg_pause_s:.1f} s" if m.avg_pause_s is not None else ""
        return f"{m.pause_count} pauses{avg}"
    if skill == "eye_contact" and m.facing_ratio is not None:
        return f"facing the camera {m.facing_ratio * 100:.0f}% of the time"
    if skill == "posture" and m.posture_stability is not None:
        return f"posture steadiness {m.posture_stability * 100:.0f}%"
    return "not measured"


def safe_delete_recording(path: str | None) -> None:
    """Delete a recording only if it is inside the recordings folder."""
    if not path:
        return
    try:
        target = Path(path).resolve()
        if target.is_file() and target.is_relative_to(config.RECORDINGS_DIR):
            target.unlink()
    except OSError:
        pass


def get_user_or_404(db: Session, user_id: int) -> models.User:
    user = db.get(models.User, user_id)
    if user is None:
        raise HTTPException(404, "User not found")
    return user


def get_session_or_404(db: Session, session_id: int) -> models.PracticeSession:
    session = db.get(models.PracticeSession, session_id)
    if session is None:
        raise HTTPException(404, "Session not found")
    return session


def user_sessions(db: Session, user_id: int) -> list[models.PracticeSession]:
    """All sessions of a user, oldest first."""
    stmt = (
        select(models.PracticeSession)
        .where(models.PracticeSession.user_id == user_id)
        .order_by(models.PracticeSession.created_at, models.PracticeSession.id)
    )
    return list(db.scalars(stmt))


def first_earlier_scores(db: Session, s: models.PracticeSession) -> dict[str, float]:
    """The first score of each skill, from sessions before this one only."""
    first: dict[str, float] = {}
    for earlier in user_sessions(db, s.user_id):
        if earlier.id == s.id:
            break
        for sc in earlier.scores:
            first.setdefault(sc.skill, sc.score)
    return first


def build_report(db: Session, s: models.PracticeSession) -> schemas.Report:
    by_skill = {sc.skill: sc for sc in s.scores}
    first_scores = first_earlier_scores(db, s)
    items: list[schemas.SkillReport] = []
    for skill in schemas.SKILLS:
        sc = by_skill.get(skill)
        items.append(
            schemas.SkillReport(
                skill=skill,
                label=feedback.LABELS[skill],
                measured=measured_text(skill, s.measurement),
                grade=sc.grade if sc else None,
                score=sc.score if sc else None,
                rules=list(sc.rules_fired) if sc else [],
                tip=feedback.template_tip(skill, sc.score if sc else None),
                trend=feedback.trend_text(sc.score if sc else None, first_scores.get(skill)),
            )
        )
    # weakest first; skills with no score go to the end
    items.sort(key=lambda i: (i.score is None, i.score if i.score is not None else 0))
    fb = s.feedback
    return schemas.Report(
        session_id=s.id,
        created_at=s.created_at,
        readiness=s.readiness,
        summary=fb.summary if fb else "",
        tips_source=fb.source if fb else "template",
        ai_tips=list(fb.tips) if fb else [],
        skills=items,
        time_note=feedback.time_note(s.duration_s, s.target_time_s),
    )


# ---------- users ----------

@app.post("/api/users", response_model=schemas.UserOut, status_code=201)
def create_user(body: schemas.UserCreate, db: Session = Depends(get_db)):
    user = models.User(name=body.name.strip())
    db.add(user)
    db.commit()
    return schemas.UserOut(id=user.id, name=user.name)


def profile(user: models.User) -> schemas.ProfileOut:
    return schemas.ProfileOut(id=user.id, name=user.name, email=user.email, created_at=user.created_at)


@app.get("/api/users/{user_id}", response_model=schemas.ProfileOut)
def get_user(user_id: int, db: Session = Depends(get_db)):
    return profile(get_user_or_404(db, user_id))


@app.patch("/api/users/{user_id}", response_model=schemas.ProfileOut)
def update_user(user_id: int, body: schemas.UserUpdate, db: Session = Depends(get_db)):
    user = get_user_or_404(db, user_id)
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(user, field, value)
    commit_account(db)
    return profile(user)


@app.delete("/api/users/{user_id}/data", status_code=204)
def delete_all_user_data(user_id: int, db: Session = Depends(get_db)):
    """'Delete all my data': removes the user, sessions, scores, feedback and recordings."""
    user = get_user_or_404(db, user_id)
    paths = [s.recording_path for s in user.sessions]
    db.delete(user)
    db.commit()
    for p in paths:
        safe_delete_recording(p)


# ---------- sign in (demo level: see "Security notes" in README.md) ----------

def commit_account(db: Session) -> None:
    """Save a user. The database refuses an email that another user already has."""
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "This email is already used by another account.") from None


@app.post("/api/auth/register", response_model=schemas.AccountOut, status_code=201)
def register(body: schemas.RegisterIn, db: Session = Depends(get_db)):
    user = models.User(name=body.name, email=body.email, password_hash=auth.hash_password(body.password))
    db.add(user)
    commit_account(db)
    return schemas.AccountOut(id=user.id, name=user.name, email=user.email)


@app.post("/api/auth/login", response_model=schemas.AccountOut)
def login(body: schemas.LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(models.User).where(models.User.email == body.email.strip().lower()))
    if not auth.verify_password(body.password, user.password_hash if user else None):
        raise HTTPException(401, "Wrong email or password.")
    return schemas.AccountOut(id=user.id, name=user.name, email=user.email)


@app.get("/api/demo", response_model=schemas.DemoOut)
def demo_account():
    """The demo sign-in details, for the "Fill demo account" button."""
    if not config.DEMO_MODE:
        raise HTTPException(404, "Demo mode is off")
    return schemas.DemoOut(email=config.DEMO_EMAIL, password=config.DEMO_PASSWORD)


# ---------- sessions ----------

@app.post("/api/sessions", response_model=schemas.Report, status_code=201)
def create_session(body: schemas.SessionCreate, db: Session = Depends(get_db)):
    get_user_or_404(db, body.user_id)

    scored = [(k, getattr(body.scores, k)) for k in schemas.SKILLS if getattr(body.scores, k)]
    readiness = body.scores.readiness
    if readiness is None and scored:
        # Fallback only: Module 3 should send the real overall score.
        readiness = sum(v.score for _, v in scored) / len(scored)

    s = models.PracticeSession(
        user_id=body.user_id,
        duration_s=body.duration_s,
        target_time_s=body.target_time_s,
        recording_path=body.recording_path,
        readiness=readiness,
        measurement=models.Measurement(**body.measurements.model_dump()),
        scores=[
            models.Score(skill=k, grade=v.grade, score=v.score, rules_fired=v.rules)
            for k, v in scored
        ],
    )

    weakest = min(scored, key=lambda kv: kv[1].score)[0] if scored else None
    gemini = None
    if scored:
        # The new session is not saved yet, so these are all earlier ones.
        earlier = [p.readiness for p in user_sessions(db, body.user_id) if p.readiness is not None]
        prompt = feedback.build_prompt(readiness, [(k, v.grade, v.score) for k, v in scored], earlier)
        gemini = feedback.ask_gemini(prompt)
    if gemini:
        summary, tips = gemini
        s.feedback = models.Feedback(summary=summary, tips=tips, source="gemini")
    else:
        s.feedback = models.Feedback(
            summary=feedback.template_summary(readiness, weakest), tips=[], source="template"
        )

    db.add(s)
    db.commit()
    return build_report(db, s)


@app.get("/api/sessions/{session_id}/report", response_model=schemas.Report)
def get_report(session_id: int, db: Session = Depends(get_db)):
    return build_report(db, get_session_or_404(db, session_id))


@app.delete("/api/sessions/{session_id}", status_code=204)
def delete_session(session_id: int, db: Session = Depends(get_db)):
    s = get_session_or_404(db, session_id)
    path = s.recording_path
    db.delete(s)
    db.commit()
    safe_delete_recording(path)


# ---------- progress ----------

@app.get("/api/users/{user_id}/progress", response_model=schemas.Progress)
def get_progress(user_id: int, db: Session = Depends(get_db)):
    get_user_or_404(db, user_id)
    sessions = user_sessions(db, user_id)
    points = [
        schemas.ProgressPoint(
            session_id=s.id,
            created_at=s.created_at,
            readiness=s.readiness,
            skills={sc.skill: sc.score for sc in s.scores},
        )
        for s in sessions
    ]
    weakest = None
    if points and points[-1].skills:
        weakest = min(points[-1].skills, key=points[-1].skills.get)
    with_score = [p.readiness for p in points if p.readiness is not None]
    change = round(with_score[-1] - with_score[0], 1) if len(with_score) >= 2 else None
    return schemas.Progress(
        user_id=user_id, sessions=points, weakest_skill=weakest, change_in_readiness=change
    )

# Temporary in-memory tracker for Module 2 analysis progress
ANALYSIS_STATUS: dict[str, dict] = {}


@app.get("/api/sessions/{session_id}/status")
def get_analysis_status(session_id: str):
    """Returns live progress for Module 2's analysing.html page."""
    return ANALYSIS_STATUS.get(
        session_id,
        {
            "progress": 10,
            "step": 1,
            "status": "processing",
            "message": "Preparing local audio and video pipelines…",
            "warnings": [],
            "report_url": f"/?session_id={session_id}",
        },
    )

# Shared styles and layout (used by all modules).
app.mount("/shared", StaticFiles(directory=SHARED_DIR), name="shared")

# Module 2 frontend (must be mounted before "/" so it is not hidden).
app.mount("/module2", StaticFiles(directory=MODULE2_STATIC_DIR), name="module2")

# The simple website. Must be mounted last so it does not hide /api routes.
app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")

# Shared styles and layout (used by all modules).
app.mount("/shared", StaticFiles(directory=SHARED_DIR), name="shared")

# The simple website. Must be mounted last so it does not hide /api routes.
app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
