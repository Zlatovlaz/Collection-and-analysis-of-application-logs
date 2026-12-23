# Collection-and-analysis-of-application-logs
Репозиторий для работы над кейсом "Распределённый мониторинг Linux-серверов"

## Состав

- `Agent/` — C++ агент: читает JSONL-логи и отправляет пачки на сервер.
- `Server/` — FastAPI: приём/валидация/выдача событий (`docs/api.md`).
- `Data Base/` — Rust-сервис `log-db` + Redis: долговременное хранение и выборки.
- `Frontend/` — React-панель.
- `Deployment/` — docker-compose для `redis + db + server`.

## Быстрый запуск (DB + API)

```bash
cd Deployment
LOG_TOKEN=dev-token docker compose up --build
```

API: `http://localhost:8000` (см. `docs/api.md`).  
DB service (внутренний): `http://localhost:8081/health`.
