import os
from typing import Any

import httpx


class InMemoryStorage:

    def __init__(self):
        self.events = []

    def add_events(self, events: list[dict]) -> None:
        for event in events:
            self.events.append({**event, "id": len(self.events) + 1})

    def list_events(
        self,
        source_id=None,
        app=None,
        level=None,
        ts_from=None,
        ts_to=None,
        limit=50,
        offset=0,
    ):
        found = [
            e
            for e in self.events
            if (source_id is None or e["source_id"] == source_id)
            and (app is None or e["app"] == app)
            and (level is None or e["level"] == level)
            and (ts_from is None or e["event_ts"] >= ts_from)
            and (ts_to is None or e["event_ts"] < ts_to)
        ]
        found.sort(key=lambda e: (e["event_ts"], e["id"]), reverse=True)
        page = found[offset : offset + limit + 1]
        return [dict(e) for e in page[:limit]], len(page) > limit

    def error_summary(self, source_id=None, app=None, ts_from=None, ts_to=None):
        groups: dict[tuple[str, str], dict[str, Any]] = {}
        for e in self.events:
            if e.get("level") != "ERROR":
                continue
            if source_id is not None and e.get("source_id") != source_id:
                continue
            if app is not None and e.get("app") != app:
                continue
            ts = e.get("event_ts", "")
            if ts_from is not None and ts < ts_from:
                continue
            if ts_to is not None and ts >= ts_to:
                continue
            code = e.get("code") or "UNKNOWN"
            key = (e.get("app", ""), code)
            item = groups.get(key)
            if item is None:
                groups[key] = {
                    "app": key[0],
                    "code": key[1],
                    "count": 1,
                    "last_seen": ts,
                    "sample_message": e.get("message", ""),
                }
            else:
                item["count"] += 1
                if ts >= item["last_seen"]:
                    item["last_seen"] = ts
                    item["sample_message"] = e.get("message", "")
        items = list(groups.values())
        items.sort(key=lambda x: (-x["count"], x["last_seen"]), reverse=False)
        # sort: count desc, last_seen desc
        items.sort(key=lambda x: (-x["count"], x["app"], x["code"]))
        # fix last_seen desc within same count
        items.sort(key=lambda x: (-x["count"], x["last_seen"]), reverse=False)
        items.sort(key=lambda x: x["last_seen"], reverse=True)
        items.sort(key=lambda x: x["count"], reverse=True)
        return items


class DBServiceStorage:
    """Storage adapter that delegates persistence to the Rust DB service (Redis-backed)."""

    def __init__(self, base_url: str, timeout: float = 5.0):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _client(self) -> httpx.Client:
        return httpx.Client(base_url=self.base_url, timeout=self.timeout)

    def add_events(self, events: list[dict]) -> None:
        if not events:
            return
        # DB service assigns IDs; we send events as-is.
        payload = {"events": events}
        with self._client() as client:
            resp = client.post("/internal/events", json=payload)
            resp.raise_for_status()

    def list_events(
        self,
        source_id=None,
        app=None,
        level=None,
        ts_from=None,
        ts_to=None,
        limit=50,
        offset=0,
    ):
        params: dict[str, Any] = {"limit": limit, "offset": offset}
        if source_id is not None:
            params["source_id"] = source_id
        if app is not None:
            params["app"] = app
        if level is not None:
            params["level"] = level
        if ts_from is not None:
            params["from"] = ts_from
        if ts_to is not None:
            params["to"] = ts_to

        with self._client() as client:
            resp = client.get("/internal/events", params=params)
            resp.raise_for_status()
            data = resp.json()

        items = data.get("items", [])
        has_more = bool(data.get("has_more", False))
        return items, has_more

    def error_summary(self, source_id=None, app=None, ts_from=None, ts_to=None):
        params: dict[str, Any] = {}
        if source_id is not None:
            params["source_id"] = source_id
        if app is not None:
            params["app"] = app
        if ts_from is not None:
            params["from"] = ts_from
        if ts_to is not None:
            params["to"] = ts_to
        with self._client() as client:
            resp = client.get("/internal/errors/summary", params=params)
            resp.raise_for_status()
            data = resp.json()
        return data.get("items", [])


def create_storage():
    """Select storage backend.

    - DB_SERVICE_URL: use Rust/Redis DB service (recommended for real deployments).
    - fallback: in-memory storage (keeps local dev/tests self-contained).
    """
    db_url = os.environ.get("DB_SERVICE_URL")
    if db_url:
        timeout = float(os.environ.get("DB_SERVICE_TIMEOUT", "5"))
        return DBServiceStorage(db_url, timeout=timeout)
    return InMemoryStorage()
