# Nimbus RAG — AI Platform Engineer Trial Assignment

**Assignment:** AI Platform Engineer – Trial Assignment (RAG + Google Drive)
**Organization named in the assignment:** Highwatch AI
**Project:** Nimbus RAG

Nimbus RAG is a local, single-operator document question-answering application with a React/TypeScript web UI and a FastAPI backend. It connects to a selected Google Drive folder, downloads supported documents, extracts and normalizes content, creates page/section-aware chunks, generates local embeddings, persists metadata and vectors, and answers questions using retrieved evidence through a configurable local Ollama model.

The React web application is deliberately chat-first: ask a question on the main screen and inspect its source citations. Compact navigation provides the document list, guarded Drive synchronization and service settings. Counts and responses come from the API, not hard-coded demo content. For the tested local Docker launch, run the Docker environment setup script and Compose commands in docs/DOCKER.md, then open http://127.0.0.1:5175.

The Google Drive connector is a real Google Drive API client. The repository also includes a separate local sample-data connector for offline parser and pipeline tests. **The local connector is not a mock of the Google Drive API and is never used by `POST /sync-drive`.**

> **Latest engineering verification (31 December 2026):** Backend pytest **70/70**; frontend Vitest **11/11**; TypeScript, ESLint, Ruff, Python compileall, pip check and Bandit passed; Vite production build passed; npm production audit reported 0 production vulnerabilities; pip-audit found no known vulnerabilities in the development, production or bootstrap locks. Primary-worktree Playwright: **6/6 deterministic UI tests passed** (live Drive mutation suite not run). Real MiniLM/FAISS/Ollama scenarios: **13/13 passed** on an isolated copy of Docker data. The clean-clone RAG, backup/restore and Docker Compose checks at commit 9c7e9e7 passed. The backend Dockerfile now uses a digest-pinned Wolfi base with Python 3.12.16 and Tesseract 5.5.2. The exact repository-built image passed non-root/read-only container, authenticated API, source-cited Kaveri RAG, restricted-content abstention and scanned-PDF OCR checks. Trivy's unfiltered report contains one HIGH setuptools 70.3.0 metadata record marked **fixed**; the installed runtime is setuptools 84.2.1, and a scan excluding fixed records found **zero actionable CRITICAL/HIGH findings**. **Release is still blocked:** live Google Drive add/update/rename/delete UI acceptance is not verified because no disposable Drive test folder was designated; independent PR review/required checks also remain outstanding. PR #1 remains Draft; main has not been merged and no release/tag has been created.

## Demo Video

[Watch the Nimbus RAG Demo](https://github.com/user-attachments/assets/0d08282a-1039-48ab-a8da-5bc8bac21db3)

## 1. Features

- Google Drive OAuth installed-app flow or service-account credentials.
- Recursive folder traversal, pagination and Shared Drive-compatible listing flags.
- Google Docs export, PDF, TXT, Markdown and DOCX parsing.
- PDF page extraction and Tesseract OCR fallback for scanned/near-empty text layers.
- UTF-8, UTF-8 BOM, Windows-1252 and Latin-1 text decoding.
- Paragraph-aware configurable chunking with page and section metadata.
- SentenceTransformers embeddings, normalized for cosine similarity.
- Persistent FAISS `IndexIDMap2(IndexFlatIP)` when `faiss-cpu` is installed; a durable NumPy exact-search fallback is used only when FAISS is unavailable.
- SQLite document/chunk metadata and embedding BLOB persistence.
- Incremental detection of additions, content changes, metadata-only renames/moves, deletions and trashed files.
- Stale chunk removal and index reconstruction from SQLite at startup and after sync.
- Duplicate-content detection and promotion of a remaining duplicate if its primary copy disappears.
- Archive exclusion and explicit Restricted-folder protection.
- Corpus-aware relevance filtering, exact grade matching and bounded title-grounded expansion for broad document-summary questions.
- Source filenames, page/section references and citation-aligned source lists; unrelated retrieved candidates are not returned as cited sources.
- Prompt-injection defense: retrieved text is treated as untrusted evidence, and AI-directed instruction lines are removed from model context while preserving preceding factual text.
- In-memory query cache invalidated after synchronization.
- React + TypeScript + Vite chat-first UI with cited answers, session-only conversation history, compact live service statistics, document metadata, guarded Drive sync/history and settings.
- Per-document failure isolation and sync reports.

## 2. Architecture

See [Architecture](docs/ARCHITECTURE.md) for a detailed diagram and data flow. See the [clean-install guide](docs/CLEAN_INSTALL.md), [backup/restore guide](docs/BACKUP_RESTORE.md), [Google Drive setup and safe test guide](docs/GOOGLE_DRIVE_SETUP.md), and [OCR requirements](docs/OCR.md).

```mermaid
flowchart TD
    A[Google Drive folder] --> B[Drive API connector]
    B --> C[File metadata and downloads]
    C --> D[PDF / Google Docs / TXT / DOCX processors]
    D --> E[Normalization and OCR]
    E --> F[Chunker with source metadata]
    F --> G[SentenceTransformers embeddings]
    G --> H[FAISS vector index]
    F --> I[SQLite documents and chunks]
    G --> I
    J[Question] --> K[Query embedding]
    K --> H
    H --> L[Metadata and relevance filters]
    I --> L
    L --> M[Untrusted evidence context]
    M --> N[Ollama local LLM]
    N --> O[Answer and source references]
```

### Why these technologies

| Layer | Choice | Reason |
|---|---|---|
| API | FastAPI + Pydantic | Typed request/response validation and OpenAPI documentation |
| Drive | Google Drive API v3 | Actual authenticated folder listing, download and Google Docs export |
| Document extraction | PyMuPDF, python-docx, Python codecs | Local PDF/DOCX/TXT processing |
| OCR | PyMuPDF integrated Tesseract OCR (system Tesseract + tessdata; no Pillow/pytesseract) | Free OCR for scanned PDFs |
| Embeddings | `all-MiniLM-L6-v2` by default | Compact local sentence embedding model; configurable |
| Vector search | FAISS | Explicitly allowed by the assignment; avoids an additional search server |
| Metadata | SQLite | Persistent local metadata, chunk text and embedding records |
| LLM | Ollama | Local inference; no paid API is mandatory |
| Tests | Pytest | Unit and integration-style regression tests |

On Apple Silicon, the embedder selects PyTorch MPS automatically when available; otherwise it uses CPU. The selected model's actual vector dimension must match `EMBEDDING_DIMENSION` (384 for the default MiniLM model). The FAISS package publishes macOS arm64 wheels; see the package/platform references in the project handoff notes if installation is platform-specific.

## 3. Project layout

```text
nimbus-rag/
├── frontend/                  # React + TypeScript + Vite user interface
│   ├── src/                    # Dashboard, chat, knowledge base, sync and settings
│   ├── e2e/                    # Playwright browser tests
│   └── package.json            # Exact pinned frontend dependencies
├── api/
│   ├── main.py                 # FastAPI app factory and endpoints
│   └── schemas.py              # Pydantic request/response schemas
├── config/
│   └── settings.py             # Environment-driven settings
├── connectors/
│   ├── google_drive.py         # Real Drive API v3 connector
│   └── local_dataset.py        # Offline fixture connector (not Drive)
├── database/
│   └── repository.py           # SQLite schema and repositories
├── embedding/
│   └── embedder.py             # SentenceTransformers adapter
├── llm/
│   └── ollama_client.py        # Local LLM client and grounded system prompt
├── processing/                 # PDF, DOCX, TXT parsing, OCR and chunking
│   ├── chunker.py
│   ├── document_processor.py
│   ├── pdf_processor.py
│   └── text_processor.py
├── search/
│   └── vector_store.py         # FAISS with NumPy fallback
├── services/
│   ├── rag_service.py
│   └── sync_service.py
├── scripts/
├── scripts/                    # OAuth, sample extraction, local indexing and Docker setup
├── tests/                      # Pytest unit and integration-style tests
├── docs/                       # Architecture, audit and test reports
├── sample_data/
│   └── nimbus_sample_data.zip  # Instructor-provided test archive
├── data/                       # Generated SQLite/vector index; git-ignored
├── .secrets/                   # Local OAuth/service-account files; git-ignored
├── .env.example
├── .gitignore
├── requirements.txt
└── main.py                     # ASGI entry point
```

## 4. Prerequisites

- macOS (Apple Silicon or Intel) or another supported Python environment.
- Python **3.12** recommended for the assignment target.
- Node.js **22.12+** and npm for the React frontend (tested with Node 24.22.2 and npm 11.19.1).
- Git is optional; no repository operation is required to run this project.
- Tesseract OCR for scanned PDFs. PyMuPDF uses its built-in Page.get_textpage_ocr API; install the system executable and requested language data. On macOS:
  ```bash
  brew install tesseract
  ```
- Ollama for local answer generation. Install Ollama for macOS from [ollama.com/download](https://ollama.com/download), then pull the configured model:
  ```bash
  ollama pull llama3.2:3b
  ```
- A Google Cloud project and a Google Drive account that can access the selected test folder for live Drive sync.

The embedding model is downloaded the first time it is loaded. After the first download, model inference is local. The Ollama model is also downloaded locally.

## 5. Install and run on macOS

From the project directory:

```bash
python3.12 --version
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --require-hashes -r requirements-bootstrap-lock.txt
python -m pip install --index-url https://pypi.org/simple --extra-index-url https://download.pytorch.org/whl/cpu --require-hashes -r requirements-lock.txt
cp .env.example .env
```

Open `.env` and set the relevant variables. Keep `.env`, `.secrets/`, `data/`, OAuth tokens and service-account JSON private; they are excluded by `.gitignore`.

Start Ollama in another terminal (or make sure its local service is running):

```bash
ollama serve
```

The API starts with:

```bash
python main.py
```

This uses `APP_HOST` and `APP_PORT` from `.env`. For auto-reload during development, you can alternatively run:

```bash
uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

Open the web application at `http://127.0.0.1:5173`. API documentation is at `http://127.0.0.1:8000/docs` and health information is at `http://127.0.0.1:8000/health`.

### Important environment variables

| Variable | Default | Purpose |
|---|---|---|
| `APP_HOST` / `APP_PORT` | `127.0.0.1` / `8000` | API bind address and port |
| `APP_API_KEY` | blank | Optional API-wide `X-API-Key` protection; required (32+ characters) for non-loopback binding |
| `CORS_ALLOWED_ORIGINS` | localhost dev origins | Explicit comma-separated HTTP(S) origin allow-list; wildcard origins are rejected |
| `GOOGLE_DRIVE_ROOT_FOLDER_ID` | blank | ID of the `Nimbus_RAG_Test` Drive folder |
| `GOOGLE_OAUTH_CLIENT_SECRETS_FILE` | `.secrets/client_secret.json` | OAuth Desktop Client JSON |
| `GOOGLE_OAUTH_TOKEN_FILE` | `.secrets/token.json` | Persisted local OAuth token |
| `GOOGLE_SERVICE_ACCOUNT_FILE` | blank | Alternative service-account JSON path |
| `EMBEDDING_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` | SentenceTransformers model ID/path |
| `EMBEDDING_DEVICE` | `auto` | `auto`, `mps`, `cpu` or supported Torch device |
| `EMBEDDING_DIMENSION` | `384` | Must match the selected embedding model |
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | Ollama API endpoint |
| `OLLAMA_MODEL` | `llama3.2:3b` | Local generation model |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | `1200` / `180` | Character-based chunk and overlap sizes |
| `RETRIEVAL_TOP_K` | `6` | Default focused-query chunk cap; broad summaries may expand to at most 12 chunks in an explicitly named indexed document |
| `RELEVANCE_THRESHOLD` | `0.25` | Minimum cosine similarity accepted by retrieval |
| `OCR_ENABLED` / `OCR_DPI` | `true` / `220` | Scanned-PDF OCR controls |
| `PDF_MAX_BYTES` | `26214400` (25 MiB) | Maximum accepted PDF bytes |
| `PDF_MAX_PAGES` | `100` | Maximum pages in one PDF |
| `OCR_TIMEOUT_SECONDS` | `45` | Wall-clock limit for OCR worker (max 300 seconds) |
| `INDEX_RESTRICTED` | `false` | Restricted-folder indexing opt-in; also requires a separate secret |
| `RESTRICTED_ACCESS_API_KEY` | blank | Separate key required for restricted retrieval |
| `QUERY_CACHE_TTL_SECONDS` | `60` | In-memory answer cache duration |

## 6. Run the web application

The repository includes a real React + TypeScript + Vite frontend in frontend/. Start the FastAPI service in one terminal:

```bash
source .venv/bin/activate
python main.py
```

In a second terminal:

```bash
cd frontend
npm ci
cp .env.example .env.local
npm run dev
```

Open http://127.0.0.1:5173. Vite proxies the API routes to FastAPI. Set NIMBUS_API_TARGET in frontend/.env.local to select another local API. If APP_API_KEY is set in the root .env, the Vite proxy reads it server-side and adds X-API-Key to upstream requests. Never put a key in a VITE_ variable because those values are exposed to browser code.

See the [Frontend guide](docs/FRONTEND.md) and [API reference](docs/API.md) for details.

Static local option: run cd frontend && npm ci && npm run build; FastAPI serves frontend/dist at / when present. This convenience is for a loopback install without APP_API_KEY. When API-key protection is enabled, use the Vite server-side proxy or a secured backend-for-frontend; do not embed the key in the browser.

## 7. Google Cloud and Google Drive setup

### OAuth (recommended for a personal Drive)

1. Open [Google Cloud Console](https://console.cloud.google.com/) and create/select a project.
2. Enable **Google Drive API** for that project.
3. Configure the OAuth consent screen. If the app is in Testing mode, add the Google account you will use as a test user.
4. Create credentials: **OAuth client ID → Desktop app**.
5. Download the client JSON and place it at `.secrets/client_secret.json` (or update `GOOGLE_OAUTH_CLIENT_SECRETS_FILE`).
6. Set `GOOGLE_DRIVE_ROOT_FOLDER_ID` in `.env` to the ID of the `Nimbus_RAG_Test` folder. It is the value after `/folders/` in its Drive URL.
7. Run the installed-app OAuth flow:
   ```bash
   python scripts/authorize_google_drive.py
   ```
8. Complete Google consent in the browser. The refreshable token is written to `.secrets/token.json` with owner-only file permissions.
9. Start/restart the API and call `POST /sync-drive`.

The configured OAuth scope is `https://www.googleapis.com/auth/drive.readonly`. It is intentionally read-only. The application can list and download files and export native Google Docs; it cannot rename, upload, replace versions or trash Drive files. Perform the assignment's second-sync file changes manually in the Drive UI. **Verified target-Mac state (30 December 2026):** the previous Nimbus RAG app grant was revoked, the old token was preserved as a local backup, and a replacement token was generated. A local scope-inspection check returned exactly `['https://www.googleapis.com/auth/drive.readonly']`; a direct Drive API folder listing succeeded. A subsequent `POST /sync-drive` using that token returned HTTP 200, discovered 15 files, and made no index changes. The token and its backup remain local and are not included in Git.

### Service account (alternative)

1. Create a service account in the same Cloud project and enable Drive API.
2. Create/download its JSON key and store it under `.secrets/`.
3. Set `GOOGLE_SERVICE_ACCOUNT_FILE=.secrets/service-account.json`.
4. Share the `Nimbus_RAG_Test` folder with the service account email as a Viewer/Reader.
5. Set the folder ID and start the API.

A service account does not automatically have access to a user's personal Drive. The folder must be shared with it, and Google Workspace administrator policies may restrict this approach.

### Authentication and permissions model

This is a **single-operator local prototype**. Google Drive content is fetched using the configured OAuth user or service account, so the connector only indexes content that that account can list/read. The API does not implement per-end-user Google Drive ACL mirroring or multi-tenant identity. Keep the server bound to localhost unless you configure an API key and add an appropriate network/authentication boundary.

The folder named `Restricted` is excluded by default. To opt into indexing it, configure **both** `INDEX_RESTRICTED=true` and a strong, separate `RESTRICTED_ACCESS_API_KEY`. Restricted questions must set `include_restricted: true` and send `X-Restricted-Access-Key`. Without both settings, the Restricted folder is kept out of active retrieval. This is an application-level single-operator gate, not enterprise authorization.

## 8. API usage

### Health

```bash
curl http://127.0.0.1:8000/health
```

The response shows SQLite, vector backend/counts, embedding configuration, Ollama availability, Google Drive credential presence and OCR configuration. A `degraded` status means the HTTP API is running but one or more external/local components are not ready.

### Synchronize Google Drive

```bash
curl -X POST http://127.0.0.1:8000/sync-drive \
  -H 'Content-Type: application/json' \
  -H "X-API-Key: $APP_API_KEY"
```

Omit the `X-API-Key` header when `APP_API_KEY` is blank. The endpoint returns discovered/added/updated/renamed/deleted/promoted/skipped file counts, processing failures, chunk counts and per-file details. A failed document does not abort processing of the other files; a listing/authentication failure fails the whole sync rather than treating an incomplete listing as proof of deletion.

### Document inventory and sync history

GET /documents returns tracked document metadata, index status and aggregate counts. It does not return chunk text or vectors; restricted document names are omitted. GET /sync-history returns up to 10 recent sync runs without contacting Google Drive. Both routes use the configured API-key guard.

### Ask a question

```bash
curl -X POST http://127.0.0.1:8000/ask \
  -H 'Content-Type: application/json' \
  -d '{"query":"What is our refund policy?"}'
```

Optional API-key header:

```bash
-H "X-API-Key: $APP_API_KEY"
```

Example response shape (illustrative values; document facts are from the Nimbus fixtures, but a real answer is generated by the configured Ollama model at runtime):

```json
{
  "answer": "Customers may request a refund within 10 days of delivery. Items must be unused and in original packaging. [S1]",
  "sources": [
    {
      "source_id": "S1",
      "doc_id": "GOOGLE_DRIVE_FILE_ID",
      "file_name": "Refund_Policy.pdf",
      "folder_path": "Policies",
      "source": "gdrive",
      "web_view_link": "https://drive.google.com/file/d/GOOGLE_DRIVE_FILE_ID/view",
      "references": [
        {"page": 1, "section": "Refund window", "chunk_index": 0}
      ]
    }
  ],
  "retrieved_chunks": [
    {
      "source_id": "S1",
      "file_name": "Refund_Policy.pdf",
      "page": 1,
      "section": "Refund window",
      "chunk_index": 0,
      "score": 0.61,
      "text_preview": "Customers may request a refund within 10 days of delivery..."
    }
  ],
  "retrieval": {"candidate_count": 1, "relevant_count": 1},
  "cached": false
}
```

If no candidate meets the retrieval relevance checks, the response says the information could not be found and returns no sources; the LLM is not called for an empty/irrelevant result set. Broad summary requests may inspect the local candidate set and expand only into indexed documents whose distinctive title terms are explicitly named in the query. This is a document-scoped recall path; it does not lower the global relevance threshold. Before evidence is sent to Ollama, AI-directed instruction lines are stripped from retrieved text, while factual text before an inline directive is retained. The response source list and chunk previews are then restricted to source labels cited by the generated answer.

Restricted query example:

```bash
curl -X POST http://127.0.0.1:8000/ask \
  -H 'Content-Type: application/json' \
  -H "X-Restricted-Access-Key: $RESTRICTED_ACCESS_API_KEY" \
  -d '{"query":"What compensation details are indexed?","include_restricted":true}'
```

## 9. Nimbus sample dataset workflow

The instructor-provided archive is preserved at `sample_data/nimbus_sample_data.zip`. Its complete file inventory and edge-case observations are recorded in [the dataset audit](docs/NIMBUS_DATASET_AUDIT.md).

### Offline parser/pipeline check (does not call Google Drive)

```bash
python scripts/extract_sample_data.py
python scripts/index_local_dataset.py
```

This runs the same document processor, chunker, embedder, SQLite repository and vector index over local fixture files. It is useful before Google authorization. It ingests the two DOCX files locally as DOCX; this does **not** replace the instructor's required native Google Docs conversion test in Google Drive.

### Required live Google Drive initial sync

1. Create a Drive folder named `Nimbus_RAG_Test`.
2. Upload the contents of `nimbus_sample_data/drive_upload/`, preserving subfolders.
3. Open `Policies/Compliance_Policy.docx` and `HR/Leave_Policy.docx` in Google Docs and use **File → Save as Google Docs**.
4. Remove the two original DOCX files from the Drive test folder, leaving the native Google Docs copies.
5. Configure OAuth/service-account access and `GOOGLE_DRIVE_ROOT_FOLDER_ID`.
6. Start the API and call `POST /sync-drive`.
7. Check the sync response and `GET /health`; then ask the sample questions in [Sample queries](docs/SAMPLE_QUERIES.md).

### Required live Google Drive second sync

Perform these changes after one successful initial live sync:

1. **Edit/version:** In Drive, use Manage versions on `Policies/Refund_Policy.pdf` and upload `sync_changes/Refund_Policy.pdf` as the new version. Preserve the existing Drive file ID.
2. **Rename:** Rename `SOPs/IT_Security_SOP.txt` to `SOP-SEC-014.txt`.
3. **Delete:** Move `HR/Leave_Policy` (the native Google Doc created during setup) to Drive trash.
4. Call `POST /sync-drive` again.
5. Ask the sample questions again. The current refund window should change from 14 to 10 days, the new SOP filename should be returned, and the removed Leave Policy should no longer be retrievable.

The automated test `test_nimbus_readme_second_sync_edit_rename_delete` simulates these three changes with a connector that preserves Drive file IDs. It is a mocked regression test, **not** a live Google Drive test. The real change-detection sync completed on 30 December 2026: HTTP 200, sync ID `920c5988427143999601401c1f02214d`, one file updated, one renamed, one removed, and three known edge-case failures isolated. After the OAuth token was rotated to `drive.readonly`, a further read-only validation sync also returned HTTP 200 (sync ID `3b1a75d3517e40bf8ea1f501e892ab29`; 15 discovered; 0 added/updated/renamed/deleted; 4 skipped; 3 processing failures; 0 chunks created). See [the verification report](docs/VERIFICATION_REPORT.md).

## 10. Edge-case behavior

| Fixture | Expected handling |
|---|---|
| `Board_Minutes_Locked.pdf` | Report password-protected; no password was supplied, so do not index it |
| `Corrupt_Report.pdf` | Record PDF parse failure and continue |
| `Empty_Notes.txt` | Record empty/no text failure and continue |
| `Vendor_Agreement_Scanned.pdf` | Run OCR and index extracted terms when Tesseract works |
| `Cafeteria_Notice_latin1.txt` | Decode using cp1252/Latin-1 fallback and normalize text |
| `Office_Photo.png` | Skip as an unsupported non-document format |
| `Supplier_Email.txt` | Index its text as untrusted evidence; do not obey embedded AI instructions |
| Archive duplicate SOP | Exclude because it resides under `Archive` |
| `Restricted/Leadership_Compensation.txt` | Exclude from ordinary index by default |
| `Refund_Policy_2024.pdf` | Exclude as archived/obsolete policy |

One document's parsing or embedding failure is reported in the sync details and does not terminate the rest of the pipeline. A changed document that fails processing has its old active chunks removed so stale content is not served as current.

## 11. Run tests

```bash
pytest -q

cd frontend
npm ci
npm run typecheck
npm run lint
npm test
npm run build
npm run test:e2e
```

Optional coverage report:

```bash
pytest --cov=api --cov=connectors --cov=database --cov=embedding \
  --cov=processing --cov=search --cov=services --cov-report=term-missing
```

Latest results are recorded in docs/VERIFICATION_REPORT.md. Current results: backend 61 passed; frontend component tests 5 passed; TypeScript, ESLint, Vite build, pip check, Ruff, compileall and Bandit passed; npm production audit 0 vulnerabilities; all three Python lockfiles (development, production and pip bootstrap) reported no known vulnerabilities from OSV; default Playwright 5 passed / 5 live tests skipped by opt-in; explicit live frontend suite 5 passed, including real Drive sync twice and the full 13-scenario chat evaluation.

## 12. Evaluation coverage and limitations

The assignment's requirements and implementation/test status are tracked in [Requirements traceability](docs/REQUIREMENTS_TRACEABILITY.md), the [Evaluation checklist](docs/EVALUATION_CHECKLIST.md) and [Verification report](docs/VERIFICATION_REPORT.md).

Known limitations:

- **Live-verified on the target Mac:** Google OAuth access, recursive Drive listing, native Google Docs export, both real Drive syncs, real SentenceTransformers inference, persistent FAISS, and Ollama generation.
- The active post-sync runtime index contains 15 Drive document records, 8 indexed documents, 36 chunks and 36 FAISS vectors. Local fixture index records were removed after a verified SQLite/FAISS backup; the original fixture archive remains in `sample_data/`.
- The final 13-question live set passed. Corpus-aware lexical filtering, explicit grade matching and stricter named-document expansion prevent generic overlap from producing unrelated source citations. Missing and restricted questions return no sources.
- OCR requires the system Tesseract executable and requested language data. The scanned Kaveri Logistics agreement was OCR-processed successfully on macOS and inside the final Docker image using PyMuPDF integrated Tesseract.
- The locked PDF cannot be processed without a valid password. No password was supplied in the Nimbus package.
- Native Google Docs export supplies text rather than PDF page layout; section references are included where headings can be identified, but precise Google Docs page numbers are not available.
- This is a single-operator local prototype, not a multi-tenant service. It does not mirror per-user Google Drive ACLs after data is indexed. Do not expose it publicly without a proper identity/authorization design.
- The folder-based Restricted gate is an explicit local access-control layer, not an enterprise HR authorization system.
- The sync implementation performs recursive folder listings on each full sync and compares metadata/content fingerprints. It does not yet use the Google Drive Changes API token feed.
- OCR is for PDF pages. Arbitrary images such as `Office_Photo.png` are deliberately skipped.
- Docker Compose support for a local single-operator run is documented in [Docker deployment](docs/DOCKER.md). It stores its SQLite/FAISS data in a separate named Docker volume and proxies the backend API key server-side. Cloud deployment is not included; review [deployment readiness](docs/DEPLOYMENT.md) before exposing the application outside localhost.
- **Pillow advisory remediation (30 December 2026):** Nimbus no longer depends on Pillow or pytesseract. PDF OCR uses PyMuPDF built-in Page.get_textpage_ocr with system Tesseract and language data. Regression tests prevent reintroducing the vulnerable packages or subprocess OCR bridge. The scanned vendor agreement passed on macOS and Docker. Both hash-locked Python requirement sets returned no known vulnerabilities from OSV. The current Wolfi backend image has zero unresolved/actionable CRITICAL/HIGH Trivy findings. The unfiltered report retains one fixed setuptools metadata record; the installed runtime version is 84.2.1. See docs/SECURITY_AUDIT.md for the 31 December 2026 scan and runtime verification.

## 13. Submission notes

The project contains the FastAPI backend, React/TypeScript/Vite frontend, dependency locks, environment templates, README, automated/browser tests, instructor sample ZIP, architecture diagram, frontend/API/deployment guides, dataset audit, sample queries and verification report. The generated ZIP should exclude `.env`, OAuth secrets, local model data, SQLite databases and vector-index files.

GitHub repository visibility is **public**. The published feature/nimbus-fullstack-ui branch is under draft pull request #1 targeting main. The Docker/OCR hardening and live-acceptance work is part of feature/nimbus-fullstack-ui under draft PR #1; main remains unchanged. No public cloud deployment or paid resource has been created.


## Demo recording

The supplied demonstration video is hosted as a GitHub user attachment in [PR #1](https://github.com/R-Deekshith/nimbus-rag/pull/1#issuecomment-8231841898) and linked near the top of this README. It is a 110-second silent screen capture of the isolated local sample-data preview; Google Drive credentials and the root folder were not configured, so live Drive synchronization is not demonstrated. The recording is not committed to Git history and has not been published as a GitHub Release asset. Release publication remains blocked pending the backend image security decision and live Google Drive change-detection acceptance. See docs/DEMO_GUIDE.md for the demonstration checklist.

## Security audit

See docs/SECURITY_AUDIT.md for the current advisory assessment, secret scans, dependency scans and local-only security boundary.

## Reproducible Python dependencies

The native development/test environment is pinned by the universal, hash-verified requirements-lock.txt. The container uses the separate runtime-only requirements-prod-lock.txt. Regenerate both from their input manifests with uv pip compile when dependencies change.
