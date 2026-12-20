"""Module 4 uses the shared database setup in ../shared/database.py."""
import sys
from pathlib import Path

# Put the project root on the path so `shared` can be imported when running from this folder.
_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from shared.database import Base, SessionLocal, engine, get_db  # noqa: E402,F401
