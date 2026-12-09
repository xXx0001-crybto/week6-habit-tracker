# Starter — Habit Tracker

A tiny FastAPI + SQLite service for habits and daily check-ins. You'll add two features
on branches, open PRs, and run an AI reviewer.

## Setup
```bash
pip install -r requirements.txt
pytest                      # 3 tests should pass
uvicorn main:app --reload   # http://localhost:8000  (docs at /docs)
```

## Guardrails (lint, format, tests)
```bash
pip install -r requirements-dev.txt   # adds black and ruff
ruff check .                          # lint: unused imports, likely bugs, import order
black --check .                       # format: fails if any file isn't black-formatted
pytest                                # tests: any failing test exits non-zero
```
All three exit non-zero on a problem, so CI (`.github/workflows/ci.yml`) runs them on
every push to `main` and every pull request and fails the build if any one fails.
Run `black .` and `ruff check --fix .` to fix formatting and auto-fixable lint locally.

## Endpoints
- `POST /habits` `{ "name": ... }`
- `GET /habits`
- `POST /habits/{id}/checkin` `{ "day": "2026-09-22" }`
- `GET /habits/{id}/checkins`

Validation: habit names must not be blank (trimmed, max 100 chars); `day` must be a real date in `YYYY-MM-DD`. Invalid input returns 422 with a clear message.

## Files
- `main.py` — the app
- `test_main.py` — pytest suite
- `docs/TASKS.md` — the two features to implement
