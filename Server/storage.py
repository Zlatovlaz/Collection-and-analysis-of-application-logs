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
