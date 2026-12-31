# Nimbus RAG Web Application

## Overview

The `frontend/` directory contains the user-facing React + TypeScript single-page application. It is a real client of the FastAPI service, not a static mock or a Swagger wrapper.

The application is deliberately simple and chat-first:

- **Ask Nimbus (main screen):** question submission, quick prompts, loading/error states, session-only conversation history, grounded answer text and the source references returned by the API. A compact status strip shows backend, document, Drive and model status.
- **Knowledge base:** document metadata and indexing state, text search and status filter. Chunk text and embeddings are not returned by the document-list endpoint.
- **Drive sync:** configured-state indicator, explicit confirmation before a sync, a single in-flight request guard and the actual per-run result/history.
- **Settings:** concise backend, Ollama, FAISS, Google Drive and single-operator status.

Counts and service states are sourced from the running API. The app does not create sample documents, pretend that a Drive account is authenticated, or synthesize sync results.

## Requirements

- Node.js 22.12 or newer (tested with Node 24.22.2).
- npm (tested with npm 11.19.1).
- The Nimbus FastAPI service and its local dependencies.
- A browser with modern ES2022 support.

## Development

Start the backend in the repository root:

```bash
source .venv/bin/activate
python main.py
```

The default API is `http://127.0.0.1:8000`. In another terminal:

```bash
cd frontend
npm ci
cp .env.example .env.local
npm run dev
```

Open `http://127.0.0.1:5173`.

The Vite configuration reads frontend `.env.local` plus the project-root `.env`. The API target can be set with `NIMBUS_API_TARGET` (for example `http://127.0.0.1:8000`). When `APP_API_KEY` is set in the root `.env`, the development proxy adds it to upstream API requests. An explicit `NIMBUS_API_KEY` may be used in the Vite process or the frontend local environment file. These are server-process variables: they are not prefixed with `VITE_`, injected into React, or placed in browser storage.

Example local-only frontend proxy configuration:

```dotenv
NIMBUS_API_TARGET=http://127.0.0.1:8000
# Leave blank unless the backend's APP_API_KEY is configured.
NIMBUS_API_KEY=
```

Do not put secrets in `VITE_*` variables. Vite exposes variables with that prefix in the built browser bundle.

## Build and serve

```bash
cd frontend
npm ci
npm run typecheck
npm run lint
npm test
npm run build
```

The output is `frontend/dist/`. FastAPI mounts that directory at `/` when it exists, so an API instance can serve the static UI from the same origin. This simple mode assumes the local single-operator API has no `APP_API_KEY` configured. If API-key enforcement is enabled, use the Vite server-side proxy for local use or a properly secured backend-for-frontend/reverse proxy for a hosted environment; the static browser application does not contain an API key.

The optional `VITE_API_BASE_URL` can point the built client at a separately hosted API. It is a public URL only, not a place for credentials. Cross-origin deployments must configure an explicit `CORS_ALLOWED_ORIGINS` allow-list and implement an appropriate authentication boundary.

## Test coverage

- Vitest + React Testing Library: dashboard metrics, citation rendering, visible backend failures, sync confirmation/result and unavailable backend state.
- Playwright: desktop dashboard, chat and citation, knowledge-base filtering, sync confirmation/results and mobile navigation.
- Live Playwright tests are opt-in through NIMBUS_ENABLE_LIVE_API=true and an explicit NIMBUS_API_TARGET. They verify real health/document metadata and one Ollama answer with a source citation.
- The live Google Drive sync test additionally requires NIMBUS_ENABLE_LIVE_DRIVE_SYNC=true. It must target only a disposable SQLite/FAISS snapshot with copied credentials; never point it at a production database/index or an operator working data.

The default npm run test:e2e runs deterministic browser tests with API requests intercepted. For live tests, start an isolated API and explicitly set its address, for example:

    NIMBUS_API_TARGET=http://127.0.0.1:8003 NIMBUS_ENABLE_LIVE_API=true npm run test:e2e

The Drive sync E2E remains skipped unless both opt-in variables are set.
