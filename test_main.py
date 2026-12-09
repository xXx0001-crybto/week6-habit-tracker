from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

import main
from main import app

client = TestClient(app)


def test_create_and_list_habit():
    r = client.post("/habits", json={"name": "Read 20 minutes"})
    assert r.status_code == 200
    hid = r.json()["id"]
    r2 = client.get("/habits")
    assert r2.status_code == 200
    assert any(h["id"] == hid for h in r2.json())


def test_checkin_flow():
    hid = client.post("/habits", json={"name": "Stretch"}).json()["id"]
    r = client.post(f"/habits/{hid}/checkin", json={"day": "2026-09-22"})
    assert r.status_code == 200
    r2 = client.get(f"/habits/{hid}/checkins")
    assert r2.json() == ["2026-09-22"]


def test_checkin_unknown_habit_404():
    r = client.post("/habits/99999/checkin", json={"day": "2026-09-22"})
    assert r.status_code == 404


# --- Streak (Task 1) ---------------------------------------------------------

FIXED_TODAY = date(2026, 10, 15)


@pytest.fixture
def fixed_today(monkeypatch):
    """Pin "today" so streak tests don't depend on the wall clock."""
    monkeypatch.setattr(main, "today", lambda: FIXED_TODAY)
    return FIXED_TODAY


def new_habit_with_checkins(name, *days_ago):
    hid = client.post("/habits", json={"name": name}).json()["id"]
    for n in days_ago:
        day = (FIXED_TODAY - timedelta(days=n)).isoformat()
        client.post(f"/habits/{hid}/checkin", json={"day": day})
    return hid


def streak_of(hid):
    r = client.get(f"/habits/{hid}/streak")
    assert r.status_code == 200
    return r.json()["streak"]


def test_streak_counts_consecutive_days_ending_today(fixed_today):
    hid = new_habit_with_checkins("Walk", 0, 1, 2)
    assert streak_of(hid) == 3


def test_streak_stops_at_first_gap(fixed_today):
    hid = new_habit_with_checkins("Journal", 0, 1, 3, 4)
    assert streak_of(hid) == 2


def test_streak_is_zero_without_a_checkin_today(fixed_today):
    hid = new_habit_with_checkins("Floss", 1, 2, 3)
    assert streak_of(hid) == 0


def test_streak_is_zero_with_no_checkins(fixed_today):
    hid = new_habit_with_checkins("Meditate")
    assert streak_of(hid) == 0


def test_streak_counts_duplicate_checkins_once(fixed_today):
    hid = new_habit_with_checkins("Water", 0, 0, 1, 1)
    assert streak_of(hid) == 2


def test_streak_ignores_future_checkins(fixed_today):
    hid = new_habit_with_checkins("Run", -1, 0)
    assert streak_of(hid) == 1


def test_streak_skips_malformed_stored_days(fixed_today):
    hid = new_habit_with_checkins("Read", 0)
    client.post(f"/habits/{hid}/checkin", json={"day": "not-a-date"})
    assert streak_of(hid) == 1


def test_streak_unknown_habit_404():
    r = client.get("/habits/99999/streak")
    assert r.status_code == 404
