# Data Base (log-db)

Сервис хранения событий логов для проекта. Реализован на **Rust** и использует **Redis** как хранилище.

## Зачем отдельный сервис

- Сервер (`Server/`, FastAPI) отвечает за приём/валидацию API и авторизацию.
- `log-db` отвечает за долговременное хранение и выборки.
- Сервер обращается к `log-db` по HTTP (внутренняя сеть), поэтому основной API проекта не меняется.

## Что хранится в Redis

- `logdb:next_id` — счётчик ID событий.
- `logdb:event:{id}` — JSON события.
- `logdb:events` — ZSET (`score = event_ts`, `member = "{event_ts}|{id}"`) для сортировки "новые сверху".
- `logdb:index:source:{source_id}` / `logdb:index:app:{app}` / `logdb:index:level:{level}` — множества ID (для статистики/быстрых операций).
- `logdb:errors` + `logdb:error:{app\x1fcode}` — агрегаты для сводки ошибок.

## Запуск

### 1) Redis

```bash
redis-server --save 60 1 --appendonly yes
```

### 2) DB service

```bash
cd "Data Base"
export REDIS_URL="redis://127.0.0.1:6379/"
export DB_BIND="0.0.0.0:8081"
export DB_KEY_PREFIX="logdb"
cargo run --release
```

## Переменные окружения

- `REDIS_URL` — адрес Redis (по умолчанию `redis://127.0.0.1:6379/`)
- `DB_BIND` — адрес HTTP-сервера (по умолчанию `0.0.0.0:8081`)
- `DB_KEY_PREFIX` — префикс ключей Redis (по умолчанию `logdb`)
- `RUST_LOG` — уровень логов (`log_db=info,tower_http=info`)

## HTTP API (внутренний)

### `GET /health`
Проверка сервиса и Redis.

### `POST /internal/events`
Сохраняет пачку уже провалидированных событий.

Тело:
```json
{
  "events": [
    {
      "source_id": "vm-01",
      "app": "demo-worker",
      "level": "ERROR",
      "code": "TASK_FAILED",
      "message": "Task 42 failed",
      "event_ts": "2026-11-06T12:00:00Z",
      "received_ts": "2026-11-06T12:00:03Z"
    }
  ]
}
```

Ответ:
```json
{"inserted": 1}
```

### `GET /internal/events`
Параметры: `source_id`, `app`, `level`, `from`, `to`, `limit`, `offset`.

Ответ:
```json
{"items":[...], "limit":50, "offset":0, "has_more":false}
```

### `GET /internal/errors/summary`
Параметры: `source_id`, `app`, `from`, `to`.

Ответ:
```json
{"items":[{"app":"demo-worker","code":"TASK_FAILED","count":12,"last_seen":"...","sample_message":"..."}]}
```

### `GET /internal/stats`
Техническая статистика (кол-во событий, последний ID, число групп ошибок).

## Интеграция с Server

В `Server` добавлен адаптер `DBServiceStorage`. Чтобы включить Redis-хранилище, запустите сервер с переменной:

```bash
export DB_SERVICE_URL="http://127.0.0.1:8081"
export LOG_TOKEN="test-token"
uvicorn main:app --host 0.0.0.0 --port 8000
```

Если `DB_SERVICE_URL` не задан, сервер использует in-memory storage (удобно для тестов).
