"""Settings for Module 4. All values can be changed with environment variables."""
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# The database is set up in ../shared/database.py (set DATABASE_URL there for MySQL).

# Recordings are only deleted if they are inside this folder.
RECORDINGS_DIR = Path(os.getenv("RECORDINGS_DIR", BASE_DIR / "recordings")).resolve()

load_dotenv(BASE_DIR / ".env")  # Load environment variables from .env file if it exists
# Gemini is optional. With no key, the system uses template tips.
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
# Check the current model name in Google's documentation before you use it.
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
GEMINI_TIMEOUT_S = float(os.getenv("GEMINI_TIMEOUT_S", "10"))

# Demo mode shows a "Fill demo account" button on the login screen. Set DEMO_MODE=false to turn it off.
DEMO_MODE = os.getenv("DEMO_MODE", "true").strip().lower() in ("1", "true", "yes", "on")
DEMO_EMAIL = os.getenv("DEMO_EMAIL", "demo@readytalk.test").strip().lower()
DEMO_PASSWORD = os.getenv("DEMO_PASSWORD", "demo1234")

# Score cut-offs used to choose a tip level (0-100). These are assumptions.
GOOD_SCORE = 75
FAIR_SCORE = 50
