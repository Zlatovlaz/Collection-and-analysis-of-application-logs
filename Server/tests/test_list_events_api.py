import pytest
from fastapi.testclient import TestClient

from main import app, storage

client = TestClient(app)
HEADERS = {"Authorization": "Bearer test-token"}

FIELDS = {"id", "source_id", "app", "level", "code", "message", "event_ts", "received_ts"}


@pytest.fixture(autouse=True)
def clean_state(monkeypatch):
    monkeypatch.setenv("LOG_TOKEN", "test-token")
    storage.events.clear()


def make_event(message="m", **kwargs):
    base = {
        "source_id": "vm-01",
        "app": "demo-worker",
        "level": "INFO",
        "code": None,
        "message": message,
        "event_ts": "2026-11-06T12:00:00Z",
        "received_ts": "2026-11-06T12:00:30Z",
    }
    return {**base, **kwargs}


def get(params=None):
    return client.get("/api/events", params=params, headers=HEADERS)


def test_requires_token():
    assert client.get("/api/events").status_code == 401


def test_empty_storage():
    response = get()
    assert response.status_code == 200
    assert response.json() == {"items": [], "limit": 50, "offset": 0, "has_more": False}


def test_item_has_contract_fields():
    storage.add_events([make_event(level="ERROR", code="E1")])
    item = get().json()["items"][0]
    assert set(item) == FIELDS
    assert item["code"] == "E1"


@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0},
        {"limit": 201},
        {"offset": -1},
        {"level": "DEBUG"},
        {"from": "yesterday"},
        {"to": "yesterday"},
    ],
)
def test_invalid_params_return_422(params):
    assert get(params).status_code == 422


def test_date_only_from_works():
    storage.add_events(
        [
            make_event("old", event_ts="2026-11-05T23:59:59Z"),
            make_event("new", event_ts="2026-11-06T00:00:00Z"),
        ]
    )
    items = get({"from": "2026-11-06"}).json()["items"]
    assert [e["message"] for e in items] == ["new"]


def test_pagination_flags():
    storage.add_events(
        [make_event(f"e{i}", event_ts=f"2026-11-06T12:00:0{i}Z") for i in range(3)]
    )
    first = get({"limit": 2}).json()
    assert [e["message"] for e in first["items"]] == ["e2", "e1"]
    assert first["has_more"] is True

    last = get({"limit": 2, "offset": 2}).json()
    assert [e["message"] for e in last["items"]] == ["e0"]
    assert last["has_more"] is False


def test_events_posted_by_agent_are_listed():
    body = {
        "source_id": "vm-07",
        "events": [
            {
                "timestamp": "2026-11-06T12:00:05Z",
                "app": "demo-worker",
                "level": "ERROR",
                "code": "TASK_FAILED",
                "message": "Task 42 failed",
            }
        ],
    }
    assert client.post("/api/events", json=body, headers=HEADERS).status_code == 200

    items = get({"source_id": "vm-07", "level": "ERROR"}).json()["items"]
    assert len(items) == 1
    assert items[0]["code"] == "TASK_FAILED"
    assert items[0]["event_ts"] == "2026-11-06T12:00:05Z"
    assert items[0]["received_ts"].endswith("Z")
