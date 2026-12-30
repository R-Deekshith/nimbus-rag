# Nimbus RAG HTTP API

Base URL in local development: `http://127.0.0.1:8000`.

Interactive OpenAPI documentation is available at `/docs`. All data endpoints use the existing single-operator FastAPI instance; no user login or per-user Drive authorization is implemented.

## Endpoints

| Method | Path | Purpose | API key |
|---|---|---|---|
| GET | `/health` | Service/component health and aggregate counts | No |
| GET | `/documents` | Tracked document metadata and counts | Yes, when configured |
| GET | `/sync-history` | Up to 10 most recent sync runs | Yes, when configured |
| POST | `/ask` | Retrieve evidence and generate a grounded answer | Yes, when configured |
| POST | `/sync-drive` | Read configured Drive folder and reconcile the local index | Yes, when configured |

If `APP_API_KEY` is blank (the local loopback default), API-key enforcement is not enabled. If configured, protected endpoints require `X-API-Key`. The browser UI uses the Vite development proxy to add that key server-side; the key is never included in the frontend bundle.

## Ask

Request:

```json
{
  "query": "What is the current refund policy?",
  "top_k": 6,
  "include_restricted": false
}
```

- `query`: trimmed, 2–4000 characters.
- `top_k`: optional integer 1–20 (backend retrieval default when omitted).
- `include_restricted`: defaults to false. When true, the server must have restricted indexing enabled and the caller must also supply the separate `X-Restricted-Access-Key`.

Response fields:

- `answer`: model-produced response or an explicit abstention.
- `sources[]`: source ID, document ID, file name, folder, source type, optional Drive view URL and page/section/chunk references.
- `retrieved_chunks[]`: evidence previews returned by the RAG service.
- `retrieval`: retrieval diagnostics.
- `cached`: whether the answer was served from the process-local cache.

The application displays the returned source references. It does not infer page numbers that were not supplied by the backend.

## Document metadata

`GET /documents` returns `documents[]` and aggregate `counts`. Each item contains file name, source type, folder path, status, page count when known, indexing/modified timestamps when available, optional Google Drive view URL and archive/restricted flags. Chunk text, embeddings and raw document contents are not returned.

## Synchronization

`POST /sync-drive` has no required JSON body. It requires a configured Google Drive root folder and the actual `GoogleDriveConnector`. A second sync already in progress returns HTTP 409. Configuration/authentication errors, Drive permission errors and upstream sync errors are returned as HTTP errors.

The response contains a `sync_id`, source, discovered/added/updated/renamed/deleted/promoted/skipped file counts, processing failure count, number of chunks created and per-file details. A run can complete with document-level failures; inspect `processing_failures` and `details` rather than equating HTTP 200 with every file indexed successfully.

## Sync history

`GET /sync-history` returns the 10 most recent sync records, including start/finish timestamps, status and summary counts. It is a read-only database query and does not trigger Drive access.

## Security notes

- Default Drive OAuth scope is `https://www.googleapis.com/auth/drive.readonly`.
- The API is designed for a single local operator.
- A non-loopback `APP_HOST` requires an `APP_API_KEY` at least 32 characters long.
- `CORS_ALLOWED_ORIGINS` accepts explicit HTTP(S) origins only; wildcards and URL paths are rejected.
- The health endpoint intentionally exposes service readiness and aggregate counts but not tokens, keys, file contents or document names.
- This is not a multi-tenant authorization gateway and does not mirror per-user Drive ACLs.
