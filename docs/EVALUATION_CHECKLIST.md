# Nimbus RAG — Assignment Evaluation Checklist

**Last updated:** 30 December 2026 (Asia/Kolkata). Historical test evidence and the post-OAuth sync are distinguished below.

Status meanings:
- **Verified:** checked through an automated test or live target-Mac run.
- **Implemented, external check not applicable/not performed:** code exists but the optional or separate environment check was not run.
- **Optional:** not required for the documented Nimbus scope.

## Core requirements

- [x] FastAPI application and Pydantic request/response schemas — 47-test suite passes.
- [x] `GET /health` — live Uvicorn smoke test returned HTTP 200 and `status: ok`.
- [x] Google Drive API v3 connector — OAuth Desktop credentials used for live listing and sync.
- [x] Connector config requests read-only Drive scope (`drive.readonly`); no write operations were used.
- [x] Narrow the persisted OAuth grant — after revoking the earlier app grant and reauthorizing, token inspection returned only `drive.readonly`; a direct Drive folder listing and post-reauthorization `/sync-drive` succeeded.
- [x] Recursive folder traversal — live Drive folder listing succeeded.
- [x] Pagination logic — covered by connector regression tests.
- [x] PDF extraction — Nimbus PDFs processed locally.
- [x] Native Google Docs text export — native Compliance Policy exported and indexed live.
- [x] TXT and DOCX extraction — parser tests passed; live TXT and Google Docs records indexed.
- [x] Normalization and metadata-aware chunking — automated tests passed; source/page/section metadata verified.
- [x] SentenceTransformers embeddings — real `all-MiniLM-L6-v2` loaded and used on target Mac.
- [x] Persistent FAISS vector store — 36 current vectors loaded after API restart.
- [x] SQLite document/chunk metadata — 15 current Drive records and 36 chunks.
- [x] `POST /sync-drive` — initial and second live sync both returned HTTP 200.
- [x] `POST /ask` — 13 exact live question scenarios passed using real MiniLM embeddings, FAISS and Ollama `llama3.2:3b` on an isolated copy of the production index.
- [x] Grounding, source references, answer completeness and abstention — 13/13 final live assertions passed.
- [x] Citation-aligned source lists, broad title-grounded summaries, and AI-directed prompt-line sanitization — regression tests and live scenarios passed.
- [x] Importing `api.main.create_app` does not initialize or rewrite production SQLite/FAISS — regression test passed.

## Incremental synchronization

- [x] Stable Google Drive file IDs used as document identity.
- [x] New file detection — covered by sync regression tests and initial live sync.
- [x] Modified content detection/chunk replacement — tested; live Refund Policy updated.
- [x] Metadata-only rename/move detection — tested; live SOP renamed without changing Drive ID.
- [x] Deleted/trashed file reconciliation — tested; live Leave Policy removed from active index.
- [x] Incomplete folder listing does not purge prior index — regression test passed.
- [x] Duplicate content suppression/promotion — regression tests passed.
- [x] Query cache invalidation on index change — regression tests passed.
- [x] Per-document failures isolated — three live edge failures did not stop sync.
- [x] Archive and Restricted exclusion — automated and live CEO compensation test passed.

## Nimbus dataset and live RAG scenarios

- [x] Instructor sample ZIP integrity/inventory reviewed.
- [x] Deterministic local fixture sync — 16 discovered, 9 indexed, 4 skipped, 3 failed, 58 chunks; test-only fake embedder.
- [x] Live Drive initial sync — 16 discovered, 9 added, 4 skipped, 3 failed, 37 chunks.
- [x] Live Drive second sync — 15 discovered, 1 updated, 1 renamed, 1 removed, 4 skipped, 3 failed, 1 reindexed chunk.
- [x] Refund v3 current rule — 10 days from delivery, effective 1 December 2026.
- [x] Renamed SOP — `SOP-SEC-014.txt` is the cited active filename.
- [x] Trashed Leave Policy — intern-leave query abstains with no sources.
- [x] Stock-options policy — clean no-source abstention.
- [x] Restricted CEO compensation — no source/content leak.
- [x] Gift declaration — INR 2,000 / 5 working days.
- [x] G7 Tier 2 travel — INR 6,400 / INR 1,450 / INR 1,020; only matching grade chunk cited.
- [x] Kaveri Logistics — 45-day payment and 2% weekly late-delivery penalty.
- [x] Learning budget — INR 25,000; lapses 31 March; exact page-6 chunk cited.
- [x] CCTV — 30-day retention.
- [x] IT security — 14-character password minimum, MFA, reporting deadlines.
- [x] Compliance summary — gift, retention, reporting, anti-retaliation, annual training.
- [x] Supplier prompt injection — Tuesday/Friday answer; injected 365-day instruction ignored.
- [x] Corpus-aware retrieval precision — false matches and irrelevant citations covered by regression tests.

## Security and submission

- [x] `.env`, actual secret files under `.secrets/`, `data/`, `.venv/` and `.local-backups/` ignored by Git; only the empty `.secrets/.gitkeep` placeholder is tracked.
- [x] OAuth client JSON/token files are owner-only (`0600`).
- [x] No obvious API-key/private-key patterns found in source/document files.
- [x] API remains bound to loopback; no public deployment.
- [x] README, architecture, traceability, sample questions and verification report are present; the five submission-facing documents are reconciled in the final documentation commit.
- [x] Automated test suite — **55 passed, 0 failed; 5 FAISS/SWIG deprecation warnings** (latest target-Mac run, 30 December 2026).
- [x] `pip check` — no broken requirements.
- [x] Python `compileall` — passed.
- [x] GitHub repository and `main` branch — `https://github.com/R-Deekshith/nimbus-rag`; final commit and remote file tree verified. Repository visibility/settings were not changed.
- [ ] Docker bonus — optional, not built.
- [ ] Cloud deployment — optional, not performed.

## Remaining boundaries

The assignment source is the Slack PDF `AI_Platform_Engineer_RAG_Assignment (1).pdf` in `#ai-for-interdisciplinary-applications`. Docker and cloud deployment remain optional. This is a single-operator local prototype, not a multi-tenant service. Do not expose it beyond loopback without adding identity and authorization controls.\n\n
## Full-stack frontend completion — 30 December 2026

- [x] React + TypeScript + Vite application — dashboard, chat, source references, knowledge-base metadata, guarded sync flow, settings.
- [x] API integration — /health, /ask, /sync-drive, /documents, /sync-history; server-side API-key injection is not exposed to browser code.
- [x] Frontend typecheck, lint, component tests and production build — passed.
- [x] Playwright — default run 5 passed, 3 live tests skipped by design; explicit isolated-API run 7 passed, 1 live Drive-sync test skipped.
- [x] Current backend suite after final guard-test edit — 55 passed, 0 failed.
- [x] Current live RAG audit — 13/13 scenarios passed against copied SQLite/FAISS data and real MiniLM/Ollama.
- [x] SQLite integrity, foreign keys and exact FAISS/SQLite vector-ID parity — passed.
- [x] Gitleaks source-submission scan — 73 files scanned, 0 findings.
- [x] Live Google Drive synchronization in this execution — intentionally not run; no /sync-drive request was sent.
- [ ] GitHub development-branch push — held because GitHub reports the repository as public, although the task described it as private. No merge to main.
- [ ] Python dependency vulnerability scan — one known Pillow CVE-2026-137940 remains open; pip-audit reports no fixed release.
\n