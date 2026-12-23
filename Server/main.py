import logging
import os
import secrets
from datetime import datetime, timezone
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request

from storage import create_storage
from validation import LEVELS, ValidationError, parse_timestamp, validate_event

MAX_BATCH = 1000

logger = logging.getLogger("uvicorn.error")

app = FastAPI(title="Log Collector Server")
storage = create_storage()


def check_token(authorization: str | None = Header(default=None)):
    expected = os.environ.get("LOG_TOKEN")
    if not expected:
        raise HTTPException(status_code=500, detail="LOG_TOKEN is not configured")
    if authorization is None or not secrets.compare_digest(
        authorization.encode(), f"Bearer {expected}".encode()
    ):
        raise HTTPException(status_code=401, detail="invalid token")


# Чтение событий тоже требует токен (как в контракте).
# Если команда решит открыть чтение для панели, замена на: READ_DEPS = []
READ_DEPS = [Depends(check_token)]


def parse_period(value: str | None, name: str) -> str | None:
    if value is None:
        return None
    try:
        return parse_timestamp(value)
    except ValidationError as err:
        raise HTTPException(status_code=422, detail=f"{name}: {err}")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/events", dependencies=[Depends(check_token)])
async def receive_events(request: Request):
    try:
        body = await request.json()
    except ValueError:
        raise HTTPException(status_code=422, detail="body must be valid JSON")

    events = body.get("events") if isinstance(body, dict) else None
    batch_source = body.get("source_id") if isinstance(body, dict) else None

    if not isinstance(events, list) or not events:
        raise HTTPException(status_code=422, detail="'events' must be a non-empty list")
    if len(events) > MAX_BATCH:
        raise HTTPException(status_code=413, detail=f"max {MAX_BATCH} events per batch")

    received_ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    accepted = []
    rejected = []
    for index, raw in enumerate(events):
        if isinstance(raw, dict) and not raw.get("source_id") and isinstance(batch_source, str):
            raw = {**raw, "source_id": batch_source}
        try:
            event = validate_event(raw)
        except ValidationError as err:
            rejected.append({"index": index, "reason": str(err)})
            logger.warning("rejected event %d: %s", index, err)
            continue
        event["received_ts"] = received_ts
        accepted.append(event)

    storage.add_events(accepted)
    logger.info("batch received: accepted=%d rejected=%d", len(accepted), len(rejected))
    return {"accepted": len(accepted), "rejected": rejected}


@app.get("/api/events", dependencies=READ_DEPS)
def get_events(
    source_id: str | None = None,
    app_name: Annotated[str | None, Query(alias="app")] = None,
    level: str | None = None,
    time_from: Annotated[str | None, Query(alias="from")] = None,
    time_to: Annotated[str | None, Query(alias="to")] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    if level is not None and level not in LEVELS:
        raise HTTPException(status_code=422, detail="level must be INFO, WARN or ERROR")

    items, has_more = storage.list_events(
        source_id=source_id,
        app=app_name,
        level=level,
        ts_from=parse_period(time_from, "from"),
        ts_to=parse_period(time_to, "to"),
        limit=limit,
        offset=offset,
    )
    return {"items": items, "limit": limit, "offset": offset, "has_more": has_more}


@app.get("/api/errors/summary", dependencies=READ_DEPS)
def get_error_summary(
    source_id: str | None = None,
    app_name: Annotated[str | None, Query(alias="app")] = None,
    time_from: Annotated[str | None, Query(alias="from")] = None,
    time_to: Annotated[str | None, Query(alias="to")] = None,
):
    # Summary is computed by the active storage backend.
    # InMemoryStorage gets a small local implementation; DBServiceStorage delegates to Rust service.
    if hasattr(storage, "error_summary"):
        items = storage.error_summary(
            source_id=source_id,
            app=app_name,
            ts_from=parse_period(time_from, "from"),
            ts_to=parse_period(time_to, "to"),
        )
        return {"items": items}

    # Fallback: compute from listed events (should not happen with built-in backends).
    items, _ = storage.list_events(source_id=source_id, app=app_name, level="ERROR", limit=200, offset=0)
    return {"items": items}
