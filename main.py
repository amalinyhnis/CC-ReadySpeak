"""ReadyTalk: the whole app in one server.

Run from this folder:  python -m uvicorn main:app --reload
Then open http://localhost:8000

Each module adds its API routes and its files here. The pages have short addresses, in the order of
the practice loop: sign in, record (Module 1), analyse (Module 2), progress (Module 4).
"""
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from module1_recording import router as recording
from module4_feedback.app import main as feedback

ROOT = Path(__file__).resolve().parent
SHARED_DIR = ROOT / "shared"
MODULE1_STATIC = recording.STATIC_DIR
MODULE2_STATIC = ROOT / "module2_analysis" / "static"
MODULE4_STATIC = feedback.STATIC_DIR


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Start-up and shut-down work of each module. Add Module 1 and 3 here when they have some.
    async with AsyncExitStack() as stack:
        await stack.enter_async_context(feedback.lifespan(app))
        yield


app = FastAPI(title="ReadyTalk", lifespan=lifespan)
# Error answers never repeat the input, which could be a password.
app.add_exception_handler(RequestValidationError, feedback.validation_error)

# ---------- API routes of each module ----------
app.include_router(feedback.router)  # Module 4: accounts, sessions, reports, progress
app.include_router(recording.router)  # Module 1


# ---------- pages ----------
# `/` is the sign-in page. It sends a user who is already signed in to /progress.
# Module 1: add "/record" here, mount /module1 below, and change HOME in module4_feedback/static/login.js.
PAGES = {
    "/": MODULE4_STATIC / "login.html",
    "/record": MODULE1_STATIC / "record.html",
    "/analyse": MODULE2_STATIC / "analysing.html",
    "/progress": MODULE4_STATIC / "progress.html",
    "/settings": MODULE4_STATIC / "settings.html",
}


def page_route(path: str, file: Path) -> None:
    def page() -> FileResponse:
        return FileResponse(file)
    app.get(path, include_in_schema=False, name=f"page {path}")(page)


for path, file in PAGES.items():
    page_route(path, file)

# The scripts, styles and pictures that the pages use.
app.mount("/shared", StaticFiles(directory=SHARED_DIR), name="shared")
app.mount("/module1", StaticFiles(directory=MODULE1_STATIC), name="module1")
app.mount("/module2", StaticFiles(directory=MODULE2_STATIC), name="module2")
app.mount("/module4", StaticFiles(directory=MODULE4_STATIC), name="module4")
