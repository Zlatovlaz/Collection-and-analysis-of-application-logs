# Server (FastAPI)

HTTP API для приёма и чтения логов. Контракт: `docs/api.md`.

## Режимы хранения

- По умолчанию: in-memory (для локальной разработки и тестов).
- С Redis/БД (рекомендуется): запустить `Data Base` (Rust-сервис) и задать `DB_SERVICE_URL`.

## Запуск (локально, in-memory)

```bash
cd Server
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export LOG_TOKEN="dev-token"
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

## Запуск с Redis DB service

```bash
# 1) Redis
redis-server --appendonly yes

# 2) DB service (Rust)
cd "Data Base"
REDIS_URL=redis://127.0.0.1:6379/ DB_BIND=127.0.0.1:8081 cargo run --release

# 3) Server
cd Server
export LOG_TOKEN="dev-token"
export DB_SERVICE_URL="http://127.0.0.1:8081"
uvicorn main:app --host 0.0.0.0 --port 8000
```

## Docker Compose

Из корня репозитория:

```bash
cd Deployment
LOG_TOKEN=dev-token docker compose up --build
```

Поднимет `redis` + `db` (Rust) + `server` (FastAPI). API будет на `http://localhost:8000`.
