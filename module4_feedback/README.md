# ReadyTalk Module 4: Feedback and Progress

This module saves each practice session, builds the report, gives tips and shows progress.
It also deletes recordings and data when the user asks.

## Run it

The pages run with the whole app, from `main.py` in the project root. See "Run the whole app" in the
README there. The API routes are on `router` in `app/main.py`, which the root `main.py` adds.

To run only this module's API (no pages), for example to try it in /docs:

```
cd module4_feedback
pip install -r requirements.txt
python scripts/seed_demo.py        # optional: adds a demo user with 4 fake sessions
python -m uvicorn app.main:app --reload
```

After pulling this change, delete readytalk.db and run python scripts/seed_demo.py again.
The app does not add the new `email` and `password_hash` columns to an old database.
For MySQL, create the tables again in an empty database.

## Run the tests

```
python -m pytest -q
```

The tests use a temporary database, so they do not change your data.

## The pages

These are served at `/module4/`, and the pages also at short addresses.

- `static/login.html` (at `/`) and `static/login.js`: sign in, create an account and fill in the demo
  account. A signed-in user goes to `/record`.
- `static/progress.html` (at `/progress`) and `static/app.js`: loads the progress and reports from the
  API and fills in the page. `/progress?session_id=5` opens the report of session 5.
- `static/settings.html` (at `/settings`) and `static/settings.js`: the profile, and deleting all data.
- `static/common.js`: small helpers that the other scripts use.
- `static/report.css`: the styles that only these pages need.

## Use MySQL

Create an empty database, then set this before you start the server:

```
DATABASE_URL=mysql+pymysql://USER:PASSWORD@localhost:3306/readytalk
```

Tables are created automatically on start. Without this setting, SQLite is used.

## Use Gemini (optional)

```
GEMINI_API_KEY=your-key
GEMINI_MODEL=model-name-from-google-docs
```

Gemini only receives scores and grades, including the overall scores of earlier sessions. If it is off or fails, the template tips are used.
Do not put the key in GitHub. Keep it in an environment variable.

## Demo mode

Demo mode shows the "Fill demo account" button. Change it with these environment variables:

| Name | Default |
|---|---|
| DEMO_MODE | true |
| DEMO_EMAIL | demo@readytalk.test |
| DEMO_PASSWORD | demo1234 |

Set the email and password before you run the seed script, because it creates the user with them.

## Security notes

- The login is for a demo only. The API finds data by user ID and does not check who is asking, so
  anyone who can reach the server can read, change or delete any user's data. Add real sessions or
  tokens before real users use it.
- The browser remembers only the user ID. Signing out removes it and does not delete data.
- Passwords are stored as salted scrypt hashes. They are never logged or returned.
- With DEMO_MODE on, anyone can read the demo password. Setting DEMO_MODE=false hides it, but does not
  remove a demo user that is already in the database.

## API

| Method | Path | What it does |
|---|---|---|
| POST | /api/auth/register | Create an account with a name, email and password |
| POST | /api/auth/login | Check an email and password, and return the user |
| GET | /api/demo | The demo email and password (404 when demo mode is off) |
| POST | /api/users | Create a user with a name only, for testing. This user cannot sign in |
| GET | /api/users/{id} | Get the profile |
| PATCH | /api/users/{id} | Change the name or email |
| POST | /api/sessions | Save a session and return the report |
| GET | /api/sessions/{id}/report | Get a report, with the time check (`time_note`) and the change in each skill (`trend`) |
| GET | /api/users/{id}/progress | Scores over time and weakest skill |
| DELETE | /api/sessions/{id} | Delete one session and its recording |
| DELETE | /api/users/{id}/data | Delete everything for the user |

## What the other modules must send to POST /api/sessions

Skill names: `pace`, `fillers`, `pauses`, `eye_contact`, `posture`. See `docs/sample_session.json` in the project root.

- Module 2 fills `measurements`.
- Module 3 fills `scores` (a grade, a score from 0 to 100 and the rules used, for each skill, plus `readiness`).
- Module 1 gives `duration_s`, `target_time_s` and `recording_path`.

Any part can be left out. The report then says "not measured".

## Not done yet

- The login is for a demo only. See "Security notes".
- Tip levels use score cut-offs of 75 and 50 (`app/config.py`). Change them if the team agrees on other values.
- Template tips are short examples. Improve the wording with the team.
