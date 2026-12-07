import os
import secrets
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, Header, HTTPException, Request

from storage import InMemoryStorage
from validation import ValidationError, validate_event

MAX_BATCH = 500

app = FastAPI(title="Log Collector Server")
storage = InMemoryStorage()


def check_token(authorization: str | None = Header(default=None)):
    expected = os.environ.get("LOG_TOKEN")
    if not expected:
        raise HTTPException(status_code=500, detail="LOG_TOKEN is not configured")
    if authorization is None or not secrets.compare_digest(
        authorization.encode(), f"Bearer {expected}".encode()
    ):
        raise HTTPException(status_code=401, detail="invalid token")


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
    if not isinstance(events, list) or not events:
        raise HTTPException(status_code=422, detail="'events' must be a non-empty list")
    if len(events) > MAX_BATCH:
        raise HTTPException(status_code=413, detail=f"max {MAX_BATCH} events per batch")

    received_ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    accepted = []
    rejected = []
    for index, raw in enumerate(events):
        try:
            event = validate_event(raw)
        except ValidationError as err:
            rejected.append({"index": index, "reason": str(err)})
            continue
        event["received_ts"] = received_ts
        accepted.append(event)

    storage.add_events(accepted)
    return {"accepted": len(accepted), "rejected": rejected}
