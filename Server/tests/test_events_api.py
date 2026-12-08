import pytest
from fastapi.testclient import TestClient

from main import app, storage

client = TestClient(app)
HEADERS = {"Authorization": "Bearer test-token"}
EVENT = {
    "source_id": "vm-01",
    "timestamp": "2026-11-06T12:00:00Z",
    "app": "demo-worker",
    "level": "ERROR",
    "code": "TASK_FAILED",
    "message": "Task 42 failed",
}


@pytest.fixture(autouse=True)
def clean_state(monkeypatch):
    monkeypatch.setenv("LOG_TOKEN", "test-token")
    storage.events.clear()


def test_without_token_returns_401():
    response = client.post("/api/events", json={"events": [EVENT]})
    assert response.status_code == 401


def test_wrong_token_returns_401():
    response = client.post(
        "/api/events", json={"events": [EVENT]}, headers={"Authorization": "Bearer nope"}
    )
    assert response.status_code == 401


def test_valid_batch_is_saved():
    response = client.post("/api/events", json={"events": [EVENT]}, headers=HEADERS)
    assert response.status_code == 200
    assert response.json() == {"accepted": 1, "rejected": []}
    assert len(storage.events) == 1
    assert "received_ts" in storage.events[0]


def test_bad_event_does_not_block_good_one():
    bad = {**EVENT, "level": "DEBUG"}
    response = client.post("/api/events", json={"events": [EVENT, bad]}, headers=HEADERS)
    body = response.json()
    assert response.status_code == 200
    assert body["accepted"] == 1
    assert body["rejected"][0]["index"] == 1
    assert len(storage.events) == 1


def test_empty_events_returns_422():
    response = client.post("/api/events", json={"events": []}, headers=HEADERS)
    assert response.status_code == 422


def test_too_big_batch_returns_413():
    response = client.post("/api/events", json={"events": [EVENT] * 501}, headers=HEADERS)
    assert response.status_code == 413


def test_not_json_returns_422():
    response = client.post("/api/events", content=b"not json", headers=HEADERS)
    assert response.status_code == 422
