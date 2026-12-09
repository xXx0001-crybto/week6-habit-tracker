# Week 6 — AI Code Review & Testing: Habit Tracker

**Student:** Riza Arslan
**Coding agent:** Claude (implementation and review help), Claude Code in VS Code (publishing, PRs, CodeRabbit follow-up)
**AI reviewer:** CodeRabbit
**Tasks implemented:** Task 1 (Streak) and Task 2 (Validation) from `docs/TASKS.md`

| | Branch | Pull request |
|---|---|---|
| Task 1: Streak | `feature/streak` | [#1](https://github.com/xXx0001-crybto/week6-habit-tracker/pull/1) |
| Task 2: Validation | `feature/validation` | [#2](https://github.com/xXx0001-crybto/week6-habit-tracker/pull/2) |

**How the review was done:** the line-by-line reviews below were AI-assisted. Claude helped me
probe each one-shot version and draft the findings; I checked every finding against the diff
and decided each fix and trade-off.

Each branch starts with two commits, so the PR shows what the agent wrote and what the review changed:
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
- In CI: a throwaway branch with that failing test, run through CI, [failed at the pytest step](https://github.com/xXx0001-crybto/week6-habit-tracker/actions/runs/48205285556) after ruff and black passed. Both PRs' CI runs are green.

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

[CodeRabbit's comment on PR #1](https://github.com/xXx0001-crybto/week6-habit-tracker/pull/1#issuecomment-7537149052)

- **No actionable comments.** Merge risk rated "Minimal".
- Its summary of the change was accurate: 404 for an unknown habit, 0 without a check-in
  today, distinct valid days counted backwards from today, and the edge-case tests.
- Its security note: any caller can read any habit's streak by id. That's true, but it's
  true of the whole starter app (there are no users or auth), so it isn't something this
  PR introduced.

### My review vs. CodeRabbit

| | Me | CodeRabbit |
|---|---|---|
| Unknown habit returned 200 | Found (in the one-shot code) | — (already fixed when it reviewed) |
| Malformed stored day → 500 | Found | — (already fixed) |
| Wall-clock `date.today()` in tests | Found | — (already fixed) |
| Missing edge-case tests | Found, added 8 | — (described the 8 tests correctly) |
| "No check-in today = 0" design choice | Documented as a trade-off | Restated it in the summary, didn't question it |
| No auth on habit ids | Not raised (app-wide, out of scope) | Raised as a low-risk note |

**Where it was better:** it summarised the PR well and checked the security impact,
which I didn't think about for a read-only endpoint.
**Where it was worse:** nothing for me to act on. Because it reviewed the PR after my
fixes, every bug I'd found was already gone. A clean review here means "nothing left that
it noticed", not "it would have caught the original bugs". I can't tell from this PR
whether it would have.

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
| 6 | Tests | Two tests, one input each. No blank names, impossible dates, datetimes, numbers, or check that a rejected request stores nothing. | Test gap | 16 test cases (below), 18 after CodeRabbit's review |

**Decisions (trade-offs):**
- **422, not 400.** FastAPI already returns 422 for body validation errors, so every
  validation failure has the same status and the same `detail` shape.
- **Strict `YYYY-MM-DD`.** This rejects `20260922`, which is valid ISO 8601 basic format.
  One storage format keeps sorting and the streak logic simple.
- **Trimming names** changes what's stored: `"  Read  "` becomes `"Read"`.

**Tests:** 3 blank names · name over 100 chars rejected (with its message) · exactly 100 accepted · padded 100-char name accepted · 101 spaces reports "blank" · names
trimmed · 7 malformed day strings (each checks the message and that nothing was stored) ·
a number and `null` as `day` · leap day `2028-02-29` accepted.
Against the one-shot version, 13 of the original 16 fail, including all 3 blank names and the Unix
timestamp.

### CodeRabbit's review

[CodeRabbit's review of PR #2](https://github.com/xXx0001-crybto/week6-habit-tracker/pull/2#pullrequestreview-6252641953)

1. **Minor, functional correctness ([inline comment](https://github.com/xXx0001-crybto/week6-habit-tracker/pull/2#discussion_r4850346876)):**
   `Field(max_length=100)` runs *before* my validator trims the name. So
   `" " + "x"*100 + " "` was rejected even though the trimmed name is 100 characters,
   and 101 spaces got the length error instead of "must not be empty or blank".
   **I reproduced both, and it was right.** Fixed in
   [`b4e5394`](https://github.com/xXx0001-crybto/week6-habit-tracker/commit/b4e539467c112dc6aeb779e1c95b0fcfa76ace56): the length check
   moved into the validator after trimming, with a clear message and two boundary tests.
2. **Trivial, reliability:** `field_validator` needs Pydantic 2, but `requirements.txt`
   didn't say so, so an old Pydantic 1 environment would fail at import. Valid; I added
   `pydantic>=2` in the same commit.

Its summary of the PR was accurate, and it rated the merge risk "Low".

### My review vs. CodeRabbit

| | Me | CodeRabbit |
|---|---|---|
| Whitespace-only names accepted | Found | — (already fixed) |
| No length limit | Found | — (already fixed) |
| Lenient `date` type (datetimes, Unix timestamps) | Found by sending real inputs | — (already fixed) |
| Deprecated sqlite3 date adapter | Found via `-W error::DeprecationWarning` | — (already fixed) |
| Generic error messages | Found | — (already fixed) |
| **Length checked before trimming** | **Missed.** I introduced this in my own fix | **Found**, with exact inputs to reproduce it |
| **Pydantic 2 not declared** | **Missed** | **Found** |

**Where it was better:** it found a bug in *my* fix. I added trimming and a length limit
in two different places and didn't think about which runs first. CodeRabbit knew
Pydantic's validator order, gave two concrete inputs, and both reproduced exactly. It also
spotted a dependency assumption I'd never have looked for.
**Where it was worse:** it had less context. It didn't know the agent's one-shot version
had worse problems, and its comments were about edge cases of the final code, not the
behaviour problems I found by actually calling the API with bad input.
**Heuristic I'll use:** treat each AI comment as a claim to reproduce, not a verdict.
Both of these reproduced, so I fixed them; if one hadn't, I'd have replied and skipped it.

---

## What I learned

The guardrails and the reviews caught completely different things. Ruff, black and the
tests never failed on the agent's code, because the bugs were in behaviour nobody had
written a test for yet, so "CI is green" only meant the code matched the tests that
existed. My manual review found the big behaviour bugs by sending the API real bad
input, and CodeRabbit then found a bug I had introduced in my own fix (the length limit
running before trimming), which shows a reviewer is worth having even after you've
reviewed carefully yourself. I'd trust an AI reviewer as a second pair of eyes whose
every comment I reproduce before acting on it, but not as the only review: it saw only
the final diff, and a clean review on PR #1 told me nothing about the bugs that had
already been fixed.
