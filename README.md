# Nimbus RAG — AI Platform Engineer Trial Assignment

**Assignment:** AI Platform Engineer – Trial Assignment (RAG + Google Drive)
**Organization named in the assignment:** Highwatch AI
**Project:** Nimbus RAG

Nimbus RAG is a local, single-operator document question-answering backend. It connects to a selected Google Drive folder, downloads supported documents, extracts and normalizes content, creates page/section-aware chunks, generates local embeddings, persists metadata and vectors, and answers questions using retrieved evidence through a configurable local Ollama model.

The Google Drive connector is a real Google Drive API client. The repository also includes a separate local sample-data connector for offline parser and pipeline tests. **The local connector is not a mock of the Google Drive API and is never used by `POST /sync-drive`.**

> **Final target-Mac verification (30 December 2026):** The live Drive change-detection and post-OAuth read-only validation syncs are complete. The RAG fixes were verified against an isolated byte-for-byte copy of the current SQLite/FAISS data using the installed MiniLM embedder, persistent FAISS backend and Ollama `llama3.2:3b`: **13/13 live scenarios passed**. The full offline automated suite reports **47 passed, 0 failed, 0 skipped**. `pip check`, Python compilation, OAuth-scope and secret-permission checks passed. The production SQLite and FAISS hashes were identical before and after the test run. See [the verification report](docs/VERIFICATION_REPORT.md) for failure root causes, sample results and limitations.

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
- Per-document failure isolation and sync reports.

## 2. Architecture

See [Architecture](docs/ARCHITECTURE.md) for a detailed diagram and data flow.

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
| OCR | Tesseract via pytesseract | Free OCR for scanned PDFs |
| Embeddings | `all-MiniLM-L6-v2` by default | Compact local sentence embedding model; configurable |
| Vector search | FAISS | Explicitly allowed by the assignment; avoids an additional search server |
| Metadata | SQLite | Persistent local metadata, chunk text and embedding records |
| LLM | Ollama | Local inference; no paid API is mandatory |
| Tests | Pytest | Unit and integration-style regression tests |

On Apple Silicon, the embedder selects PyTorch MPS automatically when available; otherwise it uses CPU. The selected model's actual vector dimension must match `EMBEDDING_DIMENSION` (384 for the default MiniLM model). The FAISS package publishes macOS arm64 wheels; see the package/platform references in the project handoff notes if installation is platform-specific.

## 3. Project layout

```text
nimbus-rag/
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
├── processing/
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
│   ├── authorize_google_drive.py
│   ├── extract_sample_data.py
│   └── index_local_dataset.py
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
- Git is optional; no repository operation is required to run this project.
- Tesseract OCR for scanned PDFs. On macOS:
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
python -m pip install --upgrade pip
pip install -r requirements.txt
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

Open the interactive API documentation at `http://127.0.0.1:8000/docs` and health information at `http://127.0.0.1:8000/health`.

### Important environment variables

| Variable | Default | Purpose |
|---|---|---|
| `APP_HOST` / `APP_PORT` | `127.0.0.1` / `8000` | API bind address and port |
| `APP_API_KEY` | blank | Optional API-wide `X-API-Key` protection; configure before exposing the API beyond localhost |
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
| `INDEX_RESTRICTED` | `false` | Restricted-folder indexing opt-in; also requires a separate secret |
| `RESTRICTED_ACCESS_API_KEY` | blank | Separate key required for restricted retrieval |
| `QUERY_CACHE_TTL_SECONDS` | `60` | In-memory answer cache duration |

## 6. Google Cloud and Google Drive setup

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

## 7. API usage

### Health

```bash
curl http://127.0.0.1:8000/health
```

The response shows SQLite, vector backend/counts, embedding configuration, Ollama availability, Google Drive credential presence and OCR configuration. A `degraded` status means the HTTP API is running but one or more external/local components are not ready.

### Synchronize Google Drive

```bash
curl -X POST http://127.0.0.1:8000/sync-drive \
  -H 'Content-Type: application/json' \
  -H 'X-API-Key: YOUR_APP_API_KEY'
```

Omit the `X-API-Key` header when `APP_API_KEY` is blank. The endpoint returns discovered/added/updated/renamed/deleted/promoted/skipped file counts, processing failures, chunk counts and per-file details. A failed document does not abort processing of the other files; a listing/authentication failure fails the whole sync rather than treating an incomplete listing as proof of deletion.

### Ask a question

```bash
curl -X POST http://127.0.0.1:8000/ask \
  -H 'Content-Type: application/json' \
  -d '{"query":"What is our refund policy?"}'
```

Optional API-key header:

```bash
-H 'X-API-Key: YOUR_APP_API_KEY'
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
  -H 'X-Restricted-Access-Key: YOUR_RESTRICTED_ACCESS_KEY' \
  -d '{"query":"What compensation details are indexed?","include_restricted":true}'
```

## 8. Nimbus sample dataset workflow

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

## 9. Edge-case behavior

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

## 10. Run tests

```bash
pytest -q
```

Optional coverage report:

```bash
pytest --cov=api --cov=connectors --cov=database --cov=embedding \
  --cov=processing --cov=search --cov=services --cov-report=term-missing
```

The final target-Mac automated regression run collected **47 tests** and completed with **47 passed, 0 failed, 0 skipped**, plus 5 SWIG/FAISS deprecation warnings (`pytest -q`; 2.30 seconds). Most automated tests use deterministic `FakeEmbedder` and `FakeLLM` doubles for repeatability; these are mocked unit/integration tests, not real-model evaluations. Separately, the recorded live `POST /ask` audit passed **13/13 scenarios** using the real SentenceTransformers `all-MiniLM-L6-v2` embedder, a FAISS snapshot and Ollama `llama3.2:3b`. That live audit covers positive answers, clean abstentions, restricted-content exclusion, source attribution, answer completeness and supplier prompt-injection resistance. `pip check` and `compileall` passed. See [Verification report](docs/VERIFICATION_REPORT.md).

## 11. Evaluation coverage and limitations

The assignment's requirements and implementation/test status are tracked in [Requirements traceability](docs/REQUIREMENTS_TRACEABILITY.md), the [Evaluation checklist](docs/EVALUATION_CHECKLIST.md) and [Verification report](docs/VERIFICATION_REPORT.md).

Known limitations:

- **Live-verified on the target Mac:** Google OAuth access, recursive Drive listing, native Google Docs export, both real Drive syncs, real SentenceTransformers inference, persistent FAISS, and Ollama generation.
- The active post-sync runtime index contains 15 Drive document records, 8 indexed documents, 36 chunks and 36 FAISS vectors. Local fixture index records were removed after a verified SQLite/FAISS backup; the original fixture archive remains in `sample_data/`.
- The final 13-question live set passed. Corpus-aware lexical filtering, explicit grade matching and stricter named-document expansion prevent generic overlap from producing unrelated source citations. Missing and restricted questions return no sources.
- OCR requires the system Tesseract executable and the requested language pack. The Nimbus scanned PDF OCR test passed with the available Tesseract executable.
- The locked PDF cannot be processed without a valid password. No password was supplied in the Nimbus package.
- Native Google Docs export supplies text rather than PDF page layout; section references are included where headings can be identified, but precise Google Docs page numbers are not available.
- This is a single-operator local prototype, not a multi-tenant service. It does not mirror per-user Google Drive ACLs after data is indexed. Do not expose it publicly without a proper identity/authorization design.
- The folder-based Restricted gate is an explicit local access-control layer, not an enterprise HR authorization system.
- The sync implementation performs recursive folder listings on each full sync and compares metadata/content fingerprints. It does not yet use the Google Drive Changes API token feed.
- OCR is for PDF pages. Arbitrary images such as `Office_Photo.png` are deliberately skipped.
- Docker and cloud deployment are not included because they are optional assignment items and the target is a low-cost native macOS run.

## 12. Submission notes

The project contains the source code, dependency file, environment template, README, automated tests, instructor sample ZIP, architecture diagram, dataset audit, sample queries and verification report. The generated ZIP should exclude `.env`, OAuth secrets, local model data, SQLite databases and vector-index files.

GitHub publication is tracked separately in the verification report. The GitHub API reported this repository as **public** at the time of the final documentation audit; the assignment does not prescribe repository visibility. Confirm the intended audience and switch it to private in GitHub Settings if public access is not intended. No deployment or paid resource was created. Docker and deployment remain optional and are not claimed as completed.
