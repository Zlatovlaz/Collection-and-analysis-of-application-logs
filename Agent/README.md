# Log Agent

читает дописываемый JSONL-файл и отправляет завершённые строки пакетами на сервер. токен берёт из `LOG_AGENT_TOKEN`.

Сборка (CMake 3.28+, Ninja, C++20 modules, Git и OpenSSL):

```bash
cmake -S . -B build -G Ninja
cmake --build build
```

libcurl и nlohmann/json загружаются через FetchContent при конфигурации.

запуск из каталога проекта:

```bash
cp config.example.json config.json
export LOG_AGENT_TOKEN='your-token'
./build/log-agent --config config.json
```

`--once` обрабатывает один пакет и возвращает ненулевой код при неудачной доставке. адрес сервера задаётся полностью в `server_url`; HTTP разрешён только для loopback, для остальных адресов нужен HTTPS. сервер должен отвечать `200` и `{"accepted": N}`, где `N` — количество событий в отправленном пакете.

Пример одной строки `events.jsonl`:

```json
{"timestamp":"2026-12-07T12:00:00Z","app":"demo","level":"INFO","message":"started"}
```
