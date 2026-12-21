"""Module 1: recording upload API.

POST   /api/recordings            save a recording after consent and checks
GET    /api/recordings/{id}       details (for Module 2 and 4)
GET    /api/recordings/{id}/file  the video file (for Module 2)
DELETE /api/recordings/{id}       one-click delete of the file and its row

Files go to module1_recording/uploads/<user_id>/. Nothing is sent to a third party.
"""
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from . import validation as check

ROOT = Path(__file__).resolve().parent
UPLOAD_DIR = ROOT / "uploads"
STATIC_DIR = ROOT / "static"
DB_PATH = ROOT.parent / "readytalk.db"

router = APIRouter(prefix="/api/recordings", tags=["recordings"])


def db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with db() as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS recordings (
                id TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                filename TEXT NOT NULL,
                mime_type TEXT NOT NULL,
                duration_sec REAL NOT NULL,
                allocated_sec INTEGER NOT NULL,
                time_status TEXT NOT NULL,
                consent_at TEXT NOT NULL,
                created_at TEXT NOT NULL
            )"""
        )


init_db()


def user_exists(conn: sqlite3.Connection, user_id: int) -> bool:
    """True if the user exists. If there is no users table yet, do not block."""
    try:
        return conn.execute("SELECT 1 FROM users WHERE id = ?", (user_id,)).fetchone() is not None
    except sqlite3.OperationalError:
        return True


def get_owned(conn: sqlite3.Connection, recording_id: str, user_id: int) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM recordings WHERE id = ? AND user_id = ?", (recording_id, user_id)).fetchone()
    if row is None:
        check.fail("NOT_FOUND", "This recording was not found.", 404)
    return row


@router.post("", status_code=201)
async def upload_recording(
    user_id: int = Form(...),
    consent: bool = Form(False),
    consent_at: str = Form(""),
    allocated_sec: int = Form(...),
    client_duration: float = Form(0),
    file: UploadFile = File(...),
):
    if not consent:
        check.fail("NO_CONSENT", "You need to agree to the recording notice first.", 403)
    check.check_allocated(allocated_sec)
    ext = check.check_type(file.content_type)

    with db() as conn:
        if not user_exists(conn, user_id):
            check.fail("UNKNOWN_USER", "Please sign in again.", 401)

    folder = UPLOAD_DIR / str(user_id)
    folder.mkdir(parents=True, exist_ok=True)
    recording_id = uuid.uuid4().hex
    path = folder / f"{recording_id}{ext}"

    try:
        size = 0
        with open(path, "wb") as out:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > check.MAX_BYTES:
                    check.fail("FILE_TOO_LARGE", "This file is too large. Record a shorter run.", 413)
                out.write(chunk)
        if size == 0:
            check.fail("EMPTY_FILE", "The recording is empty. Record again.")

        duration = check.inspect(path, client_duration)
        status = check.time_status(duration, allocated_sec)

        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with db() as conn:
            conn.execute(
                "INSERT INTO recordings VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (recording_id, user_id, path.name, file.content_type.split(";")[0], duration,
                 allocated_sec, status, consent_at or now, now),
            )
    except HTTPException:
        path.unlink(missing_ok=True)  # never keep a recording that failed a check
        raise
    except Exception:
        path.unlink(missing_ok=True)
        check.fail("SERVER_ERROR", "Something went wrong while saving. Try again.", 500)

    return {
        "recording_id": recording_id,
        "duration_sec": duration,
        "allocated_sec": allocated_sec,
        "time_status": status,  # "early", "on_time" or "over"
    }


@router.get("/{recording_id}")
def recording_details(recording_id: str, user_id: int):
    with db() as conn:
        return dict(get_owned(conn, recording_id, user_id))


@router.get("/{recording_id}/file")
def recording_file(recording_id: str, user_id: int):
    with db() as conn:
        row = get_owned(conn, recording_id, user_id)
    path = UPLOAD_DIR / str(user_id) / row["filename"]
    if not path.exists():
        check.fail("NOT_FOUND", "This recording was not found.", 404)
    return FileResponse(path, media_type=row["mime_type"])


@router.delete("/{recording_id}", status_code=204)
def delete_recording(recording_id: str, user_id: int):
    with db() as conn:
        row = get_owned(conn, recording_id, user_id)
        (UPLOAD_DIR / str(user_id) / row["filename"]).unlink(missing_ok=True)
        conn.execute("DELETE FROM recordings WHERE id = ?", (recording_id,))