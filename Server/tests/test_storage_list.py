import pytest

from storage import InMemoryStorage


@pytest.fixture(params=[InMemoryStorage])  # сюда добавится класс хранилища на БД
def store(request):
    return request.param()


def make_event(message, **kwargs):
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


def messages(items):
    return [e["message"] for e in items]


@pytest.fixture
def filled(store):
    store.add_events(
        [
            make_event("a", event_ts="2026-11-06T12:00:00Z"),
            make_event("b", event_ts="2026-11-06T12:00:05Z", level="ERROR", code="E1"),
            make_event(
                "c", event_ts="2026-11-06T12:00:10Z", source_id="vm-02", app="demo-api", level="WARN"
            ),
            make_event(
                "d", event_ts="2026-11-06T12:00:20Z", source_id="vm-02", level="ERROR", code="E2"
            ),
        ]
    )
    return store


def test_newest_first_by_event_time(store):
    store.add_events(
        [
            make_event("middle", event_ts="2026-11-06T12:00:05Z"),
            make_event("oldest", event_ts="2026-11-06T12:00:01Z"),
            make_event("newest", event_ts="2026-11-06T12:00:09Z"),
        ]
    )
    items, _ = store.list_events()
    assert messages(items) == ["newest", "middle", "oldest"]


def test_same_event_time_newer_id_first(store):
    store.add_events([make_event("first"), make_event("second")])
    items, _ = store.list_events()
    assert messages(items) == ["second", "first"]


@pytest.mark.parametrize(
    "filters, expected",
    [
        ({"source_id": "vm-02"}, ["d", "c"]),
        ({"app": "demo-worker"}, ["d", "b", "a"]),
        ({"level": "ERROR"}, ["d", "b"]),
        ({"source_id": "vm-02", "level": "ERROR"}, ["d"]),
        # from включительно, to не включительно
        ({"ts_from": "2026-11-06T12:00:05Z", "ts_to": "2026-11-06T12:00:20Z"}, ["c", "b"]),
        ({"ts_from": "2026-11-06T12:00:21Z"}, []),
    ],
)
def test_filters(filled, filters, expected):
    items, has_more = filled.list_events(**filters)
    assert messages(items) == expected
    assert has_more is False


def test_pagination(store):
    store.add_events(
        [make_event(f"e{i}", event_ts=f"2026-11-06T12:00:0{i}Z") for i in range(5)]
    )
    page1, more1 = store.list_events(limit=2, offset=0)
    page2, more2 = store.list_events(limit=2, offset=2)
    page3, more3 = store.list_events(limit=2, offset=4)

    assert messages(page1) == ["e4", "e3"] and more1 is True
    assert messages(page2) == ["e2", "e1"] and more2 is True
    assert messages(page3) == ["e0"] and more3 is False


def test_error_summary_basic(store):
    store.add_events(
        [
            make_event("m1", level="ERROR", code="E1", event_ts="2026-11-06T12:00:00Z"),
            make_event("m2", level="ERROR", code="E1", event_ts="2026-11-06T12:00:10Z"),
            make_event("m3", level="ERROR", code="E2", event_ts="2026-11-06T12:00:05Z"),
            make_event("info", level="INFO"),
        ]
    )
    summary = store.error_summary()
    assert summary[0]["code"] == "E1"
    assert summary[0]["count"] == 2
    assert summary[0]["sample_message"] == "m2"
    assert summary[1]["code"] == "E2"
