class InMemoryStorage:
    """Временное хранилище событий в памяти.

    Контракт с хранилищем: метод add_events принимает список словарей с ключами
    source_id, app, level, code, message, event_ts, received_ts.
    Настоящая БД должна реализовать тот же метод.
    """

    def __init__(self):
        self.events = []

    def add_events(self, events: list[dict]) -> None:
        for event in events:
            self.events.append({**event, "id": len(self.events) + 1})
