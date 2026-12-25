"""Integration contract test: Server storage -> Rust log-db service.

Regression guard for the K1 desync (Server sent events without `id`, the
DB service required it). Runs only when DB_SERVICE_URL points at a live
log-db instance; skipped in the plain server job. CI runs it in the
`integration` job with a real Redis + log-db.
"""

import os

import pytest

DB_URL = os.environ.get("DB_SERVICE_URL")

pytestmark = pytest.mark.skipif(
    not DB_URL, reason="DB_SERVICE_URL is not set (no live log-db service)"
)

VALIDATED_EVENT = {
    "source_id": "vm-contract",
    "app": "contract-worker",
    "level": "ERROR",
    "code": "TASK_FAILED",
    "message": "Task 42 failed",
    "event_ts": "2026-11-06T12:00:00Z",
    "received_ts": "2026-11-06T12:00:03Z",
}


def test_server_payload_is_accepted_by_db_service():
    from storage import DBServiceStorage

    storage = DBServiceStorage(DB_URL)
    storage.add_events([VALIDATED_EVENT])  # raises on HTTP error (the K1 bug)

    items, _has_more = storage.list_events(app="contract-worker", limit=10, offset=0)
    assert items, "event was not stored by the DB service"
    stored = items[0]
    assert isinstance(stored["id"], int) and stored["id"] >= 1  # id assigned by DB
    assert stored["message"] == "Task 42 failed"
    assert stored["code"] == "TASK_FAILED"
