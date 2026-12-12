import pytest
from fastapi.testclient import TestClient

from main import MAX_BATCH, app, storage

client = TestClient(app)
HEADERS = {"Authorization": "Bearer test-token"}

# Событие в том виде, в каком его присылает агент: без source_id
AGENT_EVENT = {
    "timestamp": "2026-11-06T12:00:00Z",
    "app": "demo-worker",
    "level": "ERROR",
    "code": "TASK_FAILED",
    "message": "Task 42 failed",
}
EVENT = {**AGENT_EVENT, "source_id": "vm-01"}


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


def test_agent_style_batch_is_saved():
    body = {"source_id": "vm-01", "events": [AGENT_EVENT, AGENT_EVENT]}
    response = client.post("/api/events", json=body, headers=HEADERS)
    assert response.json() == {"accepted": 2, "rejected": []}
    assert storage.events[0]["source_id"] == "vm-01"


def test_source_id_is_taken_from_batch():
    body = {"source_id": "vm-07", "events": [AGENT_EVENT]}
    client.post("/api/events", json=body, headers=HEADERS)
    assert storage.events[0]["source_id"] == "vm-07"


def test_event_without_any_source_id_is_rejected():
    response = client.post("/api/events", json={"events": [AGENT_EVENT]}, headers=HEADERS)
    body = response.json()
    assert body["accepted"] == 0
    assert body["rejected"][0]["index"] == 0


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


def test_max_batch_is_accepted():
    body = {"source_id": "vm-01", "events": [AGENT_EVENT] * MAX_BATCH}
    response = client.post("/api/events", json=body, headers=HEADERS)
    assert response.json()["accepted"] == MAX_BATCH


def test_too_big_batch_returns_413():
    body = {"source_id": "vm-01", "events": [AGENT_EVENT] * (MAX_BATCH + 1)}
    response = client.post("/api/events", json=body, headers=HEADERS)
    assert response.status_code == 413


def test_not_json_returns_422():
    response = client.post("/api/events", content=b"not json", headers=HEADERS)
    assert response.status_code == 422
