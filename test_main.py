import pytest
from fastapi.testclient import TestClient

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


# --- Validation (Task 2) -----------------------------------------------------


def error_message(response):
    return response.json()["detail"][0]["msg"]


@pytest.mark.parametrize("name", ["", "   ", "\t\n"])
def test_blank_habit_name_rejected(name):
    r = client.post("/habits", json={"name": name})
    assert r.status_code == 422
    assert error_message(r) == "Habit name must not be empty or blank"


def test_overlong_habit_name_rejected():
    r = client.post("/habits", json={"name": "x" * 101})
    assert r.status_code == 422
    assert error_message(r) == "Habit name must be at most 100 characters"


def test_padded_name_within_limit_after_trimming_accepted():
    # Found by CodeRabbit: the limit used to be checked before trimming.
    r = client.post("/habits", json={"name": " " + "x" * 100 + " "})
    assert r.status_code == 200
    assert r.json()["name"] == "x" * 100


def test_long_whitespace_only_name_reports_blank():
    # Found by CodeRabbit: 101 spaces used to get the length error.
    r = client.post("/habits", json={"name": " " * 101})
    assert r.status_code == 422
    assert error_message(r) == "Habit name must not be empty or blank"


def test_habit_name_at_max_length_accepted():
    r = client.post("/habits", json={"name": "x" * 100})
    assert r.status_code == 200


def test_habit_name_is_trimmed():
    r = client.post("/habits", json={"name": "  Read 20 minutes  "})
    assert r.status_code == 200
    assert r.json()["name"] == "Read 20 minutes"


@pytest.mark.parametrize(
    "day",
    [
        "22/09/2026",  # wrong order and separator
        "2026-02-30",  # impossible date
        "2026-13-01",  # impossible month
        "",  # empty
        "20260922",  # basic ISO format, not YYYY-MM-DD
        "2026-09-22T00:00:00",  # a datetime, not a day
        "2026-9-2",  # missing zero padding
    ],
)
def test_malformed_day_rejected(day):
    hid = client.post("/habits", json={"name": "Yoga"}).json()["id"]
    r = client.post(f"/habits/{hid}/checkin", json={"day": day})
    assert r.status_code == 422
    assert error_message(r) == "Day must be a real date in YYYY-MM-DD format"
    assert client.get(f"/habits/{hid}/checkins").json() == []


@pytest.mark.parametrize("day", [1758499200, None])
def test_non_string_day_rejected(day):
    hid = client.post("/habits", json={"name": "Yoga"}).json()["id"]
    r = client.post(f"/habits/{hid}/checkin", json={"day": day})
    assert r.status_code == 422


def test_leap_day_accepted():
    hid = client.post("/habits", json={"name": "Swim"}).json()["id"]
    r = client.post(f"/habits/{hid}/checkin", json={"day": "2028-02-29"})
    assert r.status_code == 200
    assert client.get(f"/habits/{hid}/checkins").json() == ["2028-02-29"]
