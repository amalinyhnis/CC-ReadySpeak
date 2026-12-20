"""Tips for each skill.

Template tips always work. Gemini is optional and only ever receives
scores and grades, including earlier overall scores. It never receives names, recordings or transcripts.
"""
import logging

import httpx

from . import config

log = logging.getLogger("readytalk.feedback")

LABELS = {
    "pace": "Speaking pace",
    "fillers": "Filler words",
    "pauses": "Pauses",
    "eye_contact": "Eye contact",
    "posture": "Posture",
}

# Tip level is chosen from the score, so it does not depend on grade names.
TEMPLATES = {
    "pace": {
        "good": "Your pace is comfortable to follow. Keep it up.",
        "fair": "Your pace is a little off. Mark slides where you tend to rush and slow down there.",
        "weak": "Your pace is hard to follow. Practise with a timer and aim for a steady, relaxed speed.",
    },
    "fillers": {
        "good": "You use very few filler words. Nice and clear.",
        "fair": "Some filler words slip in. Try a short silent pause instead of 'um' or 'macam'.",
        "weak": "Filler words are frequent. Record yourself, find your favourite fillers and replace them with a pause.",
    },
    "pauses": {
        "good": "Your pauses feel natural.",
        "fair": "Some pauses are too long or too short. Pause at the end of each key point, not in the middle of a sentence.",
        "weak": "Pauses disturb your flow. Learn your opening lines of each section so you do not stop to think.",
    },
    "eye_contact": {
        "good": "You look at the camera well.",
        "fair": "You sometimes look away. Put a mark near the camera and glance at it often.",
        "weak": "You look away most of the time. Practise the first two minutes while looking at the camera.",
    },
    "posture": {
        "good": "Your posture is steady and upright.",
        "fair": "You move or lean a little. Stand with feet apart and keep your shoulders level.",
        "weak": "Your posture is unsteady. Try standing still while you speak and move only on purpose.",
    },
}


def level_for(score: float) -> str:
    if score >= config.GOOD_SCORE:
        return "good"
    if score >= config.FAIR_SCORE:
        return "fair"
    return "weak"


def template_tip(skill: str, score: float | None) -> str:
    if score is None:
        return "This skill could not be measured in this recording. Check your audio and lighting, then try again."
    return TEMPLATES[skill][level_for(score)]


def template_summary(readiness: float | None, weakest: str | None) -> str:
    if readiness is None:
        return "No overall score is available for this session."
    text = f"Your overall readiness is {readiness:.0f} out of 100."
    if weakest:
        text += f" Focus first on: {LABELS[weakest].lower()}."
    return text


def _time_text(seconds: int) -> str:
    """20 -> "20 s", 65 -> "1 min 5 s", 120 -> "2 min"."""
    minutes, rest = divmod(seconds, 60)
    if not minutes:
        return f"{rest} s"
    return f"{minutes} min {rest} s" if rest else f"{minutes} min"


def time_note(duration_s: float | None, target_s: float | None) -> str | None:
    """Compare the speaking time with the target. Within 10% (at least 10 s) is on time."""
    if duration_s is None or target_s is None:
        return None
    diff = duration_s - target_s
    if abs(diff) <= max(10, target_s * 0.1):
        return "You finished on time."
    length = _time_text(round(abs(diff)))
    return f"You finished {length} early." if diff < 0 else f"You went {length} over the time you set."


def trend_text(score: float | None, first: float | None) -> str | None:
    """Compare a skill score with the first earlier one. Whole numbers, as shown on the page."""
    if score is None or first is None:
        return None
    now, before = round(score), round(first)
    if now - before >= 5:
        return f"Up {now - before} points since your first session ({before} to {now})."
    if before - now >= 5:
        return f"Down {before - now} points since your first session ({before} to {now}). Worth a look."
    return "About the same as your first session."


def build_prompt(
    readiness: float | None, skills: list[tuple[str, str, float]], earlier: list[float] | None = None
) -> str:
    """Prompt with scores only. Each item is (skill, grade, score).

    `earlier` is the overall readiness of earlier sessions, oldest first.
    """
    lines = [f"- {LABELS[s]}: {g} (score {sc:.0f}/100)" for s, g, sc in skills]
    overall = f"{readiness:.0f}/100" if readiness is not None else "not available"
    history = progress = ""
    if earlier:
        history = "Earlier overall readiness: " + ", ".join(f"{e:.0f}" for e in earlier) + "\n"
        # Same line as the summary, because ask_gemini() reads only the first line as the summary.
        progress = "On the same line, mention progress since the earlier sessions in one short sentence. "
    return (
        "You are a kind presentation coach for university students. "
        "Below are anonymous scores from a practice presentation.\n"
        f"Overall readiness: {overall}\n" + history + "\n".join(lines) + "\n\n"
        "Write one short encouraging summary sentence. " + progress + "Then write up to 3 short tips, "
        "starting with the weakest skill. Use simple words. Do not invent numbers. "
        "The speaker records alone at a camera, so for eye contact say look at the camera, "
        "never the audience or the room. "
        "Describe progress only from the earlier overall scores. "
        "If the score went up, say it improved. Do not say it is steady. "
        "Format: first line is the summary, then one tip per line starting with '- '."
    )


def ask_gemini(prompt: str) -> tuple[str, list[str]] | None:
    """Return (summary, tips) or None if Gemini is off or fails."""
    if not config.GEMINI_API_KEY:
        return None
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{config.GEMINI_MODEL}:generateContent"
    )
    try:
        resp = httpx.post(
            url,
            headers={"x-goog-api-key": config.GEMINI_API_KEY},
            json={"contents": [{"parts": [{"text": prompt}]}]},
            timeout=config.GEMINI_TIMEOUT_S,
        )
        resp.raise_for_status()
        text = resp.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception as exc:  # any failure means we use template tips
        log.warning("Gemini unavailable, using template tips: %s", type(exc).__name__)
        return None

    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not lines:
        return None
    summary = lines[0]
    tips = [ln.lstrip("-* ").strip() for ln in lines[1:] if ln.startswith(("-", "*"))]
    return summary, tips[:3]
