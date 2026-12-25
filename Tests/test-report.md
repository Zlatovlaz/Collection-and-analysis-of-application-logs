# Отчёт о тестировании

- **Дата:** 2026-12-25
- **Проверенная версия/коммит:** HEAD `920b128` + исправления по ревью (эта же серия коммитов), локальное рабочее дерево
- **Окружение:** ноутбук разработчика (не сервер): Python 3.14 (venv в /tmp), Rust nightly локально (CI/Docker — stable; локальный результат подтверждает только логику, не версии), Node 24, g++ 16. Docker и Redis локально отсутствуют, сеть до GitHub в этой сессии недоступна — проверки, требующие их, помечены Not Run и покрываются CI (`integration`/`agent` jobs на ubuntu-latest).
- **Проверенные компоненты:** Agent, Server, Data Base (log-db), Frontend (build)

## Сводка по компонентам

| Проверка | Результат |
|---|---|
| Agent: сборка CMake + Ninja (FetchContent curl/json) | NOT RUN локально (нет доступа к GitHub); job `agent` в CI (cmake + g++-14) |
| Agent: ручная компиляция `g++ -fmodules-ts` + системный libcurl | PASS (проверка изменённого кода; конфигурацию CI не заменяет) |
| Agent: функциональный смоук против HTTP-stub + живой прогон против реального Server (in-memory) | PASS (частичный приём с записью rejected в журнал и exit 0, битый timestamp фильтруется локально, 500 → ретраи и checkpoint не продвигается, partial line без `\n` не отправляется, resume с checkpoint) |
| Agent CTest | NOT RUN (автоматических тестов агента нет; CI только собирает) |
| Server pytest (`Server/tests`, in-memory) | PASS — 45 passed, 1 skipped (контрактный тест без DB_SERVICE_URL) |
| Database `cargo test --locked` | PASS — 7 passed (включая десериализацию пейлоада сервера без `id`) |
| Database `cargo build --release --locked` | PASS |
| Redis integration (Server → log-db → Redis) | NOT RUN локально (нет Redis/Docker); job `integration` в CI |
| Frontend `npm ci && npm run build` | PASS |
| Docker Compose (`docker compose up --build`) | NOT RUN локально (нет Docker); YAML валиден, Dockerfile поправлены под актуальный rustc |
| CI (`.github/workflows/ci.yml`) | Добавлен; первый прогон — на GitHub после пуша |

## Сводка

| Статус | Количество |
|---|---:|
| Pass | 10 |
| Fail | 0 |
| Blocked | 0 |
| Not Run | 4 |

## Результаты

| Test ID | Статус | Комментарий / ссылка на дефект |
|---|---|---|
| TC-01 | Pass | Агент-смоук: корректные строки отправлены stub-серверу, `source_id` добавлен из конфига |
| TC-02 | Pass | Событие ERROR с `code` отправлено и принято; серверные тесты валидации проходят |
| TC-03 | Pass | ERROR без `code` отфильтровывается агентом локально; сервер отклоняет с причиной (pytest) |
| TC-04 | Pass | Повреждённые строки пропускаются с записью в журнал агента, последующие строки обрабатываются (смоук + генератор на 3000 строк: 22 битых) |
| TC-05 | Pass | Без завершающего `\n` ничего не отправляется; после дописывания строка отправлена (смоук) |
| TC-06 | Pass | После перезапуска агент продолжает с checkpoint, повторной отправки нет (смоук, run3) |
| TC-07 | Pass | Stub 500: ретраи выполнены, checkpoint не продвинут, `--once` exit 1; в daemon-режиме — повтор на следующем poll |
| TC-08 | Pass | pytest: без токена и с неверным токеном → 401 |
| TC-09 | Pass | pytest валидации + живая проверка: `200 {"accepted":1,"rejected":[{...timestamp...}]}` |
| TC-10 | Pass | Живая проверка TestClient: событие сохранено, `event_ts` и `received_ts` присутствуют раздельно, присвоен `id` |
| TC-11 | Not Run | Нужны Docker/Redis: локально нет; in-memory backend переживает только процесс. CI `integration` проверяет сохранение в Redis, но не рестарт |
| TC-12 | Not Run | Фильтры по source_id/app/level/from-to и пагинация реализованы (запросы на сервер), `npm run build` PASS; ручная проверка в браузере не выполнялась |
| TC-13 | Not Run | Бэкенд: группировка по (app, code) покрыта pytest. UI: проверка в браузере не выполнялась |
| TC-14 | Not Run | Полный путь Agent → Server → log-db/Redis → Frontend одним прогоном не выполнялся (нет Docker/Redis локально); звенья Agent → реальный Server (in-memory) и Server → TestClient проверены, Server → log-db покрыт cargo-тестами десериализации и CI job `integration` |

## Итог / замечания

Критичные находки ревью (K1–K5) исправлены и подтверждены тестами выше:
контракт Server ↔ log-db (DB присваивает `id`), актуальный rustc + `--locked`
в Dockerfile БД, частичный приём пачки агентом без падения и с продвижением
checkpoint только после записи отклонённых событий в журнал, корректный
`server_url` в примере конфига агента, серверные фильтры/пагинация в панели
и явный demo-режим (`?demo=1`) вместо молчаливой подмены данных.

Осталось открытым (честно Not Run): Docker Compose целиком, Redis-интеграция
и E2E в браузере — выполняются CI job `integration`/сборками и требуют
ручного прогона на машине с Docker. Тест TC-11 (переживаемость после
рестарта) стоит прогнать вручную через compose: `docker compose up`,
отправить событие, `docker compose restart server db`, проверить список.
