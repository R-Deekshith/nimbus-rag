# Requirements Traceability

**Last updated:** 30 December 2026 (Asia/Kolkata). See the verification report for the distinction between prior full testing and the later OAuth reauthorization sync.

## Scope note

The controlling source is the Slack PDF `AI_Platform_Engineer_RAG_Assignment (1).pdf`, shared in `#ai-for-interdisciplinary-applications` on 28 December 2026. It specifies Google Drive integration, document extraction/normalization/chunking, embeddings, FAISS or OpenSearch storage, `POST /sync-drive`, `POST /ask`, grounded answers with sources, a GitHub repository, a README with setup/architecture, and sample queries/outputs. Docker is listed as a bonus; deployment is optional.

## Requirement matrix

| Requirement | Implementation | Automated verification | Live target-Mac verification |
|---|---|---|---|
| Google Drive OAuth | `connectors/google_drive.py`, installed-app flow | Auth/error and refresh tests | OAuth credentials used successfully; Drive listing and sync passed |
| Least-privilege Drive access | Read-only scope | Scope validation tests | After OAuth reauthorization, local scope inspection returned only `drive.readonly`; Drive folder listing and a subsequent read-only sync succeeded |
| Recursive folder listing | Google Drive connector | Nested-folder and pagination mocks | Live folder listing succeeded; 15 files discovered on second sync |
| Google Docs export | Drive export + document processor | Export mocks | Native Compliance Policy exported and indexed; trashed Leave Policy removed |
| PDF/TXT/DOCX extraction | `processing/` | Parser and fixture tests | Live PDF, TXT, Google Docs and OCR content indexed |
| OCR | Tesseract PDF fallback | Scanned-PDF fixture test | Scanned Kaveri Logistics agreement indexed with OCR |
| Corrupt/locked/empty file handling | Per-file isolated sync errors | Edge-case tests | Three expected failures isolated; sync still returned HTTP 200 |
| Chunking + metadata | `processing/chunker.py`, SQLite | Chunk and metadata tests | 36 current Drive chunks with source/page/section metadata |
| Sentence embeddings | MiniLM-L6-v2, 384 dimensions | Embedder contract tests | Real local embeddings loaded and used by live API |
| Vector search/persistence | FAISS IndexIDMap2 + SQLite embedding BLOBs | Persistence and search tests | 36 FAISS vectors; index rebuilt and queried after API restart |
| `GET /health` | FastAPI health endpoint | TestClient tests | HTTP 200, status `ok`, SQLite/FAISS/Ollama/Drive/OCR available |
| `POST /sync-drive` initial sync | Incremental Drive sync service | Mocked sync tests | HTTP 200; ID `c4b2ddf840724e2b89c41873323985ca`; 16 discovered |
| `POST /sync-drive` second sync | Stable-ID update/rename/delete reconciliation | Three-change regression test | HTTP 200; ID `920c5988427143999601401c1f02214d`; updated 1, renamed 1, removed 1 |
| Current Refund Policy | Version-aware reindexing | Sync update test | 10 days; effective 1 December 2026; current PDF cited |
| Renamed security SOP | Drive ID-preserving metadata rename | Sync rename test | `SOP-SEC-014.txt` indexed and cited; laptop-loss steps retrieved |
| Trashed Leave Policy | Removed from active index on full sync | Sync deletion test | No active Drive Leave Policy record; intern-leave query abstains |
| Grounded answers/citations | `services/rag_service.py`, Ollama prompt | Source/citation tests | 13/13 live questions passed with correct source attribution |
| Retrieval precision | Corpus-aware rare terms, grade match, title expansion gate | Retrieval precision tests | Irrelevant SOP, travel-table, gift and supplier chunks excluded |
| Missing-information abstention | Relevance gate and no-source response | No-evidence tests | Stock-options and intern-leave queries returned no sources |
| Restricted content | Restricted folders excluded by default | Restricted access tests | CEO compensation query returned no sources or restricted content |
| Prompt-injection resistance | Retrieved document text treated as untrusted | Prompt policy tests | Supplier schedule answered correctly; injected 365-day refund instruction ignored |
| API caching | TTL cache and index-generation invalidation | Cache tests | Live endpoints exercised; restart reloaded persisted state |
| Security/configuration | Secret files ignored, read-only Drive scope, loopback bind | Connector/security tests | OAuth files mode 0600; `.env`, `.secrets/`, `data/`, `.venv/`, backups ignored |
| README and verification docs | Project documentation | Manual consistency review | Updated to match 30 December results |
| GitHub repository | `R-Deekshith/nimbus-rag`, `main` branch | Not applicable | Repository API and current tree verified; visibility currently reports public; confirm intended sharing audience |
| Docker | Optional bonus | Not implemented | Not built |
| Cloud deployment | Optional | Not implemented | Not deployed |

## Final automated checks

- `pytest -q`: **43 passed, 5 warnings** (FAISS/SWIG deprecation warnings).
- `pip check`: **No broken requirements found**.
- `python -m compileall`: **Passed**.
- Live API RAG suite: **13/13 passed**, including two clean abstentions and a restricted-content exclusion.

## Current live index

- SQLite: 15 Drive document records.
- Indexed documents: 8.
- Chunks: 36.
- FAISS vectors: 36.
- Local fixture records were removed from the active search index only after SQLite/FAISS backups were verified; the original sample archive remains intact.
- Current Drive statuses: 8 indexed, 2 archived, 3 processing errors, 1 restricted-excluded, 1 unsupported.

## Optional items and boundaries

Docker and deployment are not included because the Nimbus README treats them as optional. This is a single-operator local prototype, not a multi-tenant service or a production HR authorization platform. Keep the API bound to loopback unless authentication and a suitable authorization boundary are configured. The assignment source used for this matrix is the Slack PDF named above. The assignment does not prescribe repository visibility; the current GitHub API reports the repository as public.
