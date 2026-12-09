# Week 6 — AI Code Review & Testing: Habit Tracker

**Student:** Riza Arslan
**Coding agent:** Claude (implementation and review help), Claude Code in VS Code (publishing, PRs, CodeRabbit follow-up)
**AI reviewer:** CodeRabbit
**Tasks implemented:** Task 1 (Streak) and Task 2 (Validation) from `docs/TASKS.md`

| | Branch | Pull request |
|---|---|---|
| Task 1: Streak | `feature/streak` | PR_STREAK_LINK |
| Task 2: Validation | `feature/validation` | PR_VALIDATION_LINK |

**How the review was done:** the line-by-line reviews below were AI-assisted. Claude helped me
probe each one-shot version and draft the findings; I checked every finding against the diff
and decided each fix and trade-off.

Each branch has two commits, so the PR shows what the agent wrote and what the review changed:
1. **Agent one-shot implementation:** the code the agent produced from a single prompt.
2. **Fixes from manual review:** the issues I found reading the diff line by line, fixed.

---

## Part I — Guardrails

| Command | What it catches | Exit code on a problem |
|---|---|---|
| `ruff check .` | Lint: unused imports, undefined names, likely bugs (bugbear), import order, outdated syntax, lines over 88 chars | 1 |
| `black --check .` | Formatting drift: any file that isn't black-formatted | 1 |
| `pytest` | Behaviour: any failing test | 1 |

Setup: `pip install -r requirements-dev.txt`. The rules live in `pyproject.toml`
(ruff rule sets `E, W, F, I, B, UP, SIM`, line length 88). Fix locally with `black .`
and `ruff check --fix .`.

**CI:** `.github/workflows/ci.yml` runs all three on every push to `main`, every pull
request, and on demand (`workflow_dispatch`). Each step stops the job on a non-zero exit, so one failing check fails the build.

**Checking that they actually fail:**
- A throwaway test `assert 1 + 1 == 3` → `1 failed, 3 passed`, `pytest` exit code **1**.
- A file containing only `import os` → ruff `F401 'os' imported but unused`, exit code **1**.
- `x=[1,2 ,3]` → `black --check` "would reformat", exit code **1**.
- In CI: CI_FAIL_RUN

**What they caught on this project:**
- On the untouched starter, ruff found 2 lines over 88 characters and black wanted to
  reformat `main.py`. I ran `black .` in the guardrails commit, so feature PRs only
  show feature changes.
- While adding the streak tests, ruff's import-order rule (`I001`) flagged the test
  file's imports before anything was committed.
- Running the validation branch with `pytest -W error::DeprecationWarning` exposed the
  agent's use of sqlite3's deprecated default date adapter (see Task 2).

What the guardrails **can't** catch: everything in the review tables below. All of the
agent's one-shot code passed ruff, black and its own tests. The bugs were in behaviour
nobody had written a test for yet.

---

## Part II — Task 1: Streak (`GET /habits/{id}/streak`)

**One-shot prompt:**
> Implement Task 1 from docs/TASKS.md: add `GET /habits/{id}/streak` that returns the
> current run of consecutive days, up to and including today, that have a check-in.
> Add a test.

**What the agent produced:** a 13-line endpoint that loads all check-in days into a set
and counts backwards from `date.today()`, plus one happy-path test (3 days ending today).
It passed lint and tests on the first try.

### My manual review

| # | Where | Issue | Kind | Fix |
|---|---|---|---|---|
| 1 | `get_streak` | Unknown habit returns `200 {"streak": 0}`. The checkin endpoint returns 404 for the same case, so the API is inconsistent and a typo in an id looks like a real habit with no streak. | API shape | Look up the habit first; 404 if missing |
| 2 | `date.fromisoformat(r["day"])` | The starter stores `day` as any string, so one bad row (e.g. `"not-a-date"`) raises `ValueError` and the endpoint returns 500 for that habit forever. | Correctness | `parse_day()` helper that skips malformed rows |
| 3 | `date.today()` inline | "Today" can't be controlled, so tests depend on the wall clock. A test run that crosses midnight could fail. | Testability | `today()` helper that tests monkeypatch to a fixed date |
| 4 | SQL query | Duplicate same-day check-ins are allowed by the starter. The set already dedupes them, so the result was right, but `SELECT DISTINCT` makes the intent explicit. | Clarity | `SELECT DISTINCT day` |
| 5 | Test | One happy-path test. Nothing for a gap, no check-in today, no check-ins, duplicates, future days, bad data or unknown id. | Test gap | 8 tests (below) |
| 6 | Test | `from datetime import …` inside the test function. | Style | Moved to the top of the file |

**Something the agent got right:** using a set gave O(1) lookups and deduplicated days.
Future-dated check-ins also didn't inflate the streak, because counting starts at today.

**Spec decision (trade-off):** "up to and including today" means a habit not yet checked
in today has streak **0**, even if yesterday continued a long run. Many apps keep the
streak alive until midnight instead. I followed the task wording and documented it in the
docstring.

**Tests (8):** consecutive days ending today = 3 · stops at the first gap · 0 without a
check-in today · 0 with no check-ins · duplicates counted once · future check-ins ignored ·
malformed stored days skipped · unknown habit → 404.
Against the agent's one-shot version, the malformed-day test fails with `ValueError` and
the unknown-habit test fails with `200 == 404`, so the tests catch the original bugs.

### CodeRabbit's review

CODERABBIT_STREAK

### My review vs. CodeRabbit

COMPARISON_STREAK

---

## Part II — Task 2: Validation (`POST /habits`, `POST /habits/{id}/checkin`)

**One-shot prompt:**
> Implement Task 2 from docs/TASKS.md: reject empty habit names and malformed `day`
> values on `POST /habits` and the checkin endpoint with a 422/400 and a clear message.
> Add tests.

**What the agent produced:** `name: str = Field(min_length=1)` and `day: date` (pydantic
parses the date), plus two tests: `""` is rejected and `"22/09/2026"` is rejected. It
passed lint and the default test run.

### My manual review

I read the diff, then sent the one-shot version the inputs a user or attacker would try:

| Input | One-shot result | Should be |
|---|---|---|
| `name: "   "` or `"\t"` | **200**, blank habit created | 422 |
| `name:` 5,000 characters | **200** | 422 (no sensible habit name is that long) |
| `day: "2026-09-22T00:00:00"` | **200**, stored as `2026-09-22` | 422, it's a datetime |
| `day: 1758499200` (a number) | **200**, a Unix timestamp read as a date | 422 |
| `day: "2026-02-30"`, `"22/09/2026"` | 422 | 422 ✓ |
| `name: ""` | 422 | 422 ✓ |

| # | Where | Issue | Kind | Fix |
|---|---|---|---|---|
| 1 | `HabitIn.name` | `min_length=1` counts spaces, so whitespace-only names pass. That's exactly the "empty name" case the task is about. | Correctness | Validator that strips and rejects blank names; valid names are stored trimmed |
| 2 | `HabitIn.name` | No maximum length. | Correctness | `max_length=100` |
| 3 | `CheckinIn.day: date` | Pydantic's `date` type is lenient: it accepts midnight datetimes and Unix timestamps, so "malformed" values still get in. | Correctness | Keep `day: str`; accept only `YYYY-MM-DD` that is a real date |
| 4 | `INSERT … (habit_id, checkin.day)` | With `day: date`, a `date` object goes into sqlite3, which uses the default date adapter, deprecated since Python 3.12 (I run 3.14). It warns now and will break when it's removed. | Correctness / maintenance | Store the validated string |
| 5 | Error messages | The task asks for a clear message. Pydantic's were "String should have at least 1 character" and "Input should be a valid date or datetime, input is too short". | API shape | Custom messages: "Habit name must not be empty or blank", "Day must be a real date in YYYY-MM-DD format" |
| 6 | Tests | Two tests, one input each. No blank names, impossible dates, datetimes, numbers, or check that a rejected request stores nothing. | Test gap | 16 test cases (below) |

**Decisions (trade-offs):**
- **422, not 400.** FastAPI already returns 422 for body validation errors, so every
  validation failure has the same status and the same `detail` shape.
- **Strict `YYYY-MM-DD`.** This rejects `20260922`, which is valid ISO 8601 basic format.
  One storage format keeps sorting and the streak logic simple.
- **Trimming names** changes what's stored: `"  Read  "` becomes `"Read"`.

**Tests:** 3 blank names · name over 100 chars rejected · exactly 100 accepted · names
trimmed · 7 malformed day strings (each checks the message and that nothing was stored) ·
a number and `null` as `day` · leap day `2028-02-29` accepted.
Against the one-shot version, 13 of these fail, including all 3 blank names and the Unix
timestamp.

### CodeRabbit's review

CODERABBIT_VALIDATION

### My review vs. CodeRabbit

COMPARISON_VALIDATION

---

## What I learned

WHAT_I_LEARNED
