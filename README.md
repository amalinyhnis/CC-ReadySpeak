# CC-ReadySpeak

## Run the whole app

The app runs as one server from this folder. It serves every module's pages and API.

```
pip install -r requirements.txt
python module4_feedback/scripts/seed_demo.py   # optional: adds a demo user with 4 fake sessions
python -m uvicorn main:app --reload
```

Open http://localhost:8000, click "Fill demo account", then "Sign in". API documentation is at /docs.

## The pages

They follow the practice loop. `main.py` lists them in `PAGES`.

| Address | Page | File |
|---|---|---|
| / | Sign in. A signed-in user goes to /progress | `module4_feedback/static/login.html` |
| /analyse | Analysing progress (Module 2) | `module2_analysis/static/analysing.html` |
| /progress | Progress and reports (Module 4). `?session_id=5` opens one report | `module4_feedback/static/progress.html` |
| /settings | Profile and deleting data (Module 4) | `module4_feedback/static/settings.html` |

Each module's other files are served at `/module2/` and `/module4/`.

Record (Module 1) is in the sidebar but cannot be clicked yet; it shows "Coming soon". When its page
exists, add `/record` to `PAGES`, give the Record link an `href` in `shared/nav.js`, and set `HOME`
in `module4_feedback/static/login.js` to `/record`, so users start the loop by recording.

## Add a module to the app

1. Put the module's API routes on a FastAPI `APIRouter`, and add it in `main.py` with `app.include_router(...)`.
2. Add the module's pages to `PAGES`, and its folder of files with `app.mount(...)`.
3. If the module needs work at start-up, add its lifespan in `lifespan()` in `main.py`.
4. Add the module's packages to `requirements.txt`.

## Run the tests

```
python -m pytest -q tests                         # the whole site, from this folder
cd module4_feedback && python -m pytest -q        # Module 4 on its own
```

Run them separately, because each one loads Module 4 under a different name.

## shared/

Files used by all modules:

- `database.py`: the database connection that every module uses.
- `schema.sql`: the MySQL tables, for creating the database by hand.
- `style.css`: the colours, spacing and common styles for every page.
- `nav.js`: the sidebar and the signed-in user. Pages add it with one script tag.
- `layout.html`: a starter page to copy when you make a new module page.
