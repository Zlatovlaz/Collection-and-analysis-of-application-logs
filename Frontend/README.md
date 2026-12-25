# Log Monitor — Frontend

React + Vite + JavaScript interface for the team Log Monitor project.

## Run locally

Requirements: Node.js 18+.

```bash
npm install
```

Copy `.env.example` to `.env.local` and set the backend token for local development:

```env
LOG_TOKEN=your_real_backend_token
API_TARGET=http://127.0.0.1:8000
```

Start the frontend:

```bash
npm run dev
```

Open the URL printed by Vite (normally http://localhost:5173).

Build production assets:

```bash
npm run build
npm run preview
```

## Pages

- `/` — dashboard and API health
- `/events` — searchable and filterable event table
- `/errors` — groups by `(app, code)`

## Backend contract expected by the UI

Already implemented in the current project:
- `GET /health`

Expected endpoints (the backend currently may not implement these yet):
- `GET /api/events?source_id=&app=&level=&from=&to=&limit=100&offset=0`
  - accepts either an array or `{ "items": [...] }`
- `GET /api/errors/summary?from=&to=&app=&source_id=`
  - `{ "items": [{ "app": "...", "code": "...", "count": 0, "last_seen": "...", "sample_message": "..." }] }`

Event fields:
`id, source_id, app, level, code, message, event_ts, received_ts`

Demo data is shown only when explicitly requested with `?demo=1` in the page URL; otherwise API errors are displayed as errors (no silent fallback). The dashboard health indicator still calls the real `/health` endpoint.

## Authentication and deployment

The development Vite proxy reads `LOG_TOKEN` on the Node/Vite server and attaches the Bearer token to `/api` requests. The token is not included in the browser JavaScript bundle.

For production, deploy behind a server-side reverse proxy that injects the Bearer token from a server-side secret. Do not put `LOG_TOKEN` in `VITE_*` variables or frontend source code.

The activity chart is currently a visual placeholder; replace it with real time-bucketed statistics once the backend exposes an aggregation endpoint.
