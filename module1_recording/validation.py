"""Module 1: checks on an uploaded recording.

Every failure raises HTTPException with detail = {"error_code": "...", "message": "..."}.
The frontend (record.js) shows detail.message to the user.

Needs ffmpeg and ffprobe on the PATH (Windows: winget install Gyan.FFmpeg).
Without them the server falls back to the browser's own duration and skips the
stream and silence checks. It prints a warning so you notice.
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

from fastapi import HTTPException

MIN_SEC = 180          # 3 minutes
MAX_SEC = 300          # 5 minutes
TOLERANCE_SEC = 3      # slack for timer and encoder differences
MAX_BYTES = 300 * 1024 * 1024
SILENCE_DB = -50.0     # a loudest point quieter than this counts as silent
ALLOWED_TYPES = {"video/webm": ".webm", "video/mp4": ".mp4"}


def fail(code: str, message: str, status: int = 422):
    raise HTTPException(status_code=status, detail={"error_code": code, "message": message})


def check_type(content_type: str | None) -> str:
    """Return the file extension, or reject the upload."""
    base = (content_type or "").split(";")[0].strip().lower()
    if base not in ALLOWED_TYPES:
        fail("UNSUPPORTED_FORMAT", "This file type is not supported. Record again in Chrome, Edge, Firefox or Safari.", 415)
    return ALLOWED_TYPES[base]


def check_allocated(allocated_sec: int) -> None:
    if not 60 <= allocated_sec <= MAX_SEC:
        fail("BAD_ALLOCATED_TIME", "Set your allocated time between 1 and 5 minutes.")


def _run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=180)


def _decoded_duration(path: Path, ffmpeg: str) -> float | None:
    """Browser recordings often have no duration in the header, so decode the file and read the end time."""
    result = _run([ffmpeg, "-v", "error", "-stats", "-i", str(path), "-f", "null", "-"])
    times = re.findall(r"time=(\d+):(\d+):(\d+(?:\.\d+)?)", result.stderr)
    if not times:
        return None
    h, m, s = times[-1]
    return int(h) * 3600 + int(m) * 60 + float(s)


def _max_volume(path: Path, ffmpeg: str) -> float | None:
    result = _run([ffmpeg, "-hide_banner", "-nostats", "-i", str(path), "-vn", "-af", "volumedetect", "-f", "null", "-"])
    found = re.search(r"max_volume:\s*(-?[\d.]+|-inf)\s*dB", result.stderr)
    if not found:
        return None
    return float("-inf") if found.group(1) == "-inf" else float(found.group(1))


def inspect(path: Path, client_duration: float) -> float:
    """Check the saved file and return its real duration in seconds."""
    ffprobe, ffmpeg = shutil.which("ffprobe"), shutil.which("ffmpeg")
    if not (ffprobe and ffmpeg):
        print("WARNING: ffmpeg/ffprobe not found. Using the browser's duration and skipping stream checks.")
        duration = client_duration
    else:
        probe = _run([ffprobe, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)])
        if probe.returncode != 0:
            fail("CORRUPT_FILE", "This recording could not be read. Record again.")
        info = json.loads(probe.stdout or "{}")
        kinds = {s.get("codec_type") for s in info.get("streams", [])}
        if "video" not in kinds:
            fail("NO_VIDEO", "The recording has no video. Check that your camera is on and record again.")
        if "audio" not in kinds:
            fail("NO_AUDIO", "The recording has no sound. Check that your microphone is on and record again.")

        try:
            duration = float(info.get("format", {}).get("duration"))
        except (TypeError, ValueError):
            duration = _decoded_duration(path, ffmpeg) or client_duration

        loudest = _max_volume(path, ffmpeg)
        if loudest is not None and loudest < SILENCE_DB:
            fail("SILENT_AUDIO", "We could not hear any speech. Check your microphone and record again.")

    if duration <= 0:
        fail("EMPTY_FILE", "The recording is empty. Record again.")
    if duration < MIN_SEC - TOLERANCE_SEC:
        fail("TOO_SHORT", f"Your recording is {int(duration // 60)}:{int(duration % 60):02d}. It must be at least 3 minutes.")
    if duration > MAX_SEC + TOLERANCE_SEC:
        fail("TOO_LONG", "Your recording is longer than 5 minutes. Record a shorter run.")
    return round(duration, 1)


def time_status(actual: float, allocated: int) -> str:
    """Compare real length with the allocated time. Within 10% counts as on time."""
    if actual < allocated * 0.9:
        return "early"
    if actual > allocated * 1.1:
        return "over"
    return "on_time"