import pytest

from validation import ValidationError, validate_event

GOOD = {
    "source_id": "vm-01",
    "timestamp": "2026-11-06T12:00:00Z",
    "app": "demo-worker",
    "level": "ERROR",
    "code": "TASK_FAILED",
    "message": "Task 42 failed",
}


def test_valid_error_event():
    event = validate_event(GOOD)
    assert event["event_ts"] == "2026-11-06T12:00:00Z"
    assert event["code"] == "TASK_FAILED"


def test_error_without_code_is_rejected():
    bad = {k: v for k, v in GOOD.items() if k != "code"}
    with pytest.raises(ValidationError):
        validate_event(bad)


def test_info_without_code_is_ok():
    info = {k: v for k, v in GOOD.items() if k != "code"}
    info["level"] = "INFO"
    assert validate_event(info)["code"] is None


def test_unknown_level_is_rejected():
    with pytest.raises(ValidationError):
        validate_event({**GOOD, "level": "DEBUG"})


def test_missing_message_is_rejected():
    bad = {k: v for k, v in GOOD.items() if k != "message"}
    with pytest.raises(ValidationError):
        validate_event(bad)


def test_empty_message_is_allowed():
    assert validate_event({**GOOD, "message": ""})["message"] == ""


def test_long_message_is_truncated():
    event = validate_event({**GOOD, "message": "x" * 20000})
    assert len(event["message"]) == 10000


def test_timestamp_without_timezone_is_treated_as_utc():
    event = validate_event({**GOOD, "timestamp": "2026-11-06T12:00:00"})
    assert event["event_ts"] == "2026-11-06T12:00:00Z"


def test_invalid_timestamp_is_rejected():
    with pytest.raises(ValidationError):
        validate_event({**GOOD, "timestamp": "yesterday"})


def test_timestamp_is_converted_to_utc():
    event = validate_event({**GOOD, "timestamp": "2026-11-06T15:00:00+03:00"})
    assert event["event_ts"] == "2026-11-06T12:00:00Z"


def test_not_an_object_is_rejected():
    with pytest.raises(ValidationError):
        validate_event("just a string")
