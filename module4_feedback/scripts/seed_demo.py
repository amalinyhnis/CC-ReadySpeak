"""Add a demo user with 4 fake sessions, so you can see the pages without Modules 1-3.

Run from module4_feedback:  python scripts/seed_demo.py
"""
import sys
from pathlib import Path

# Lets Python find the app folder when this file is run directly.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import auth, config, models  # noqa: E402
from app.database import Base, SessionLocal, engine  # noqa: E402

# Fake output in the agreed format of Module 2 (measurements) and Module 3 (scores).
FAKE_SESSIONS = [
    dict(readiness=52, wpm=181, pause_count=4, avg_pause_s=0.6, filler_per_min=9.5, facing=0.41, posture=0.55,
         scores={"pace": ("too fast", 38), "fillers": ("too many", 40), "pauses": ("too few", 55),
                 "eye_contact": ("low", 45), "posture": ("fair", 62)}),
    dict(readiness=61, wpm=172, pause_count=6, avg_pause_s=0.9, filler_per_min=7.0, facing=0.55, posture=0.63,
         scores={"pace": ("slightly fast", 55), "fillers": ("some", 52), "pauses": ("fair", 62),
                 "eye_contact": ("fair", 58), "posture": ("fair", 66)}),
    dict(readiness=68, wpm=165, pause_count=9, avg_pause_s=1.1, filler_per_min=5.0, facing=0.64, posture=0.72,
         scores={"pace": ("good", 66), "fillers": ("some", 61), "pauses": ("good", 72),
                 "eye_contact": ("fair", 64), "posture": ("good", 76)}),
    dict(readiness=77, wpm=152, pause_count=11, avg_pause_s=1.2, filler_per_min=3.1, facing=0.78, posture=0.81,
         scores={"pace": ("good", 85), "fillers": ("few", 78), "pauses": ("good", 80),
                 "eye_contact": ("good", 76), "posture": ("good", 82)}),
]


def main() -> None:
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        if db.query(models.User).filter_by(email=config.DEMO_EMAIL).first():
            print(f"The demo user {config.DEMO_EMAIL} already exists. Nothing was added.")
            return
        user = models.User(name="Demo Student", email=config.DEMO_EMAIL,
                           password_hash=auth.hash_password(config.DEMO_PASSWORD))
        db.add(user)
        db.flush()
        for f in FAKE_SESSIONS:
            db.add(models.PracticeSession(
                user_id=user.id, duration_s=240, target_time_s=240, readiness=f["readiness"],
                measurement=models.Measurement(
                    wpm=f["wpm"], pause_count=f["pause_count"], avg_pause_s=f["avg_pause_s"],
                    filler_per_min=f["filler_per_min"], facing_ratio=f["facing"], posture_stability=f["posture"]),
                scores=[models.Score(skill=k, grade=g, score=s, rules_fired=[f"example rule for {k}"])
                        for k, (g, s) in f["scores"].items()],
                feedback=models.Feedback(summary=f"Your overall readiness is {f['readiness']} out of 100.",
                                         tips=[], source="template"),
            ))
        db.commit()
        print(f"Created demo user {config.DEMO_EMAIL} with id {user.id} and {len(FAKE_SESSIONS)} sessions.")


if __name__ == "__main__":
    main()
