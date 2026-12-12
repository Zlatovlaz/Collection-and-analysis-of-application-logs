from datetime import datetime, timezone

LEVELS = {"INFO", "WARN", "ERROR"}
MAX_MESSAGE = 10000


class ValidationError(Exception):
    pass


def _required_str(data: dict, field: str, max_len: int) -> str:
    value = data.get(field)
    if not isinstance(value, str) or not value:
        raise ValidationError(f"{field} is required and must be a non-empty string")
    if len(value) > max_len:
        raise ValidationError(f"{field} is longer than {max_len} characters")
    return value


def parse_timestamp(value: str) -> str:
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise ValidationError("timestamp is not valid ISO 8601")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def validate_event(data) -> dict:
    if not isinstance(data, dict):
        raise ValidationError("event must be an object")

    level = data.get("level")
    if not isinstance(level, str) or level not in LEVELS:
        raise ValidationError("level must be INFO, WARN or ERROR")

    message = data.get("message")
    if not isinstance(message, str):
        raise ValidationError("message is required and must be a string")

    event = {
        "source_id": _required_str(data, "source_id", 64),
        "app": _required_str(data, "app", 100),
        "level": level,
        "message": message[:MAX_MESSAGE],
        "event_ts": parse_timestamp(_required_str(data, "timestamp", 64)),
        "code": None,
    }

    if level == "ERROR":
        event["code"] = _required_str(data, "code", 100)
    elif data.get("code") is not None:
        event["code"] = _required_str(data, "code", 100)

    return event
