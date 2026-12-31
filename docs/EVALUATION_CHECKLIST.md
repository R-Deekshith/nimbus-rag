# Nimbus RAG — Assignment Evaluation Checklist

**Last updated:** 30 December 2026 (Asia/Kolkata). The dated final execution addendum at the bottom is authoritative; older 47/55-test entries are historical baselines.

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
- [x] Automated test suite — **61 passed, 0 failed; 5 FAISS/SWIG deprecation warnings** (latest target-Mac run, 30 December 2026).
- [x] `pip check` — no broken requirements.
- [x] Python `compileall` — passed.
- [x] GitHub repository and `main` branch — `https://github.com/R-Deekshith/nimbus-rag`; final commit and remote file tree verified. Repository visibility/settings were not changed.
- [x] Docker Compose local single-operator packaging — Apple Silicon backend and frontend images built; services healthy; OAuth token volume, Tesseract OCR, persistent data, API proxy, restart and restore verified.
- [x] Cloud deployment — NOT APPLICABLE to the immediate local single-operator launch; public multi-user deployment remains a future architecture project.

## Remaining boundaries

The assignment source is the Slack PDF `AI_Platform_Engineer_RAG_Assignment (1).pdf` in `#ai-for-interdisciplinary-applications`. Docker and cloud deployment remain optional. This is a single-operator local prototype, not a multi-tenant service. Do not expose it beyond loopback without adding identity and authorization controls.


## Full-stack frontend completion — 30 December 2026

- [x] React + TypeScript + Vite application — dashboard, chat, source references, knowledge-base metadata, guarded sync flow, settings.
- [x] API integration — /health, /ask, /sync-drive, /documents, /sync-history; server-side API-key injection is not exposed to browser code.
- [x] Frontend typecheck, lint, component tests and production build — passed.
- [x] Playwright — default run 5 passed / 5 live tests skipped by opt-in; explicit live Docker UI run 5/5 passed.
- [x] Current backend suite after OCR dependency-removal and Docker setup tests — 61 passed, 0 failed.
- [x] Current live RAG audit — 13/13 scenarios passed against copied SQLite/FAISS data and real MiniLM/Ollama.
- [x] SQLite integrity, foreign keys and exact FAISS/SQLite vector-ID parity — passed.
- [x] Gitleaks — current source scan 92 files / 0 findings; full nine-commit history scan / 0 findings after two reviewed YOUR_APP_API_KEY placeholder false-positive fingerprints were allowlisted.
- [x] Live Google Drive UI synchronization — two actual UI sync runs returned HTTP 200; each discovered 15 files, skipped 4, isolated 3 known processing failures; the second run was idempotent (all mutation counts zero).
- [x] Existing GitHub development branch and draft PR #1 verified; latest completion changes are local until their final tested commit is pushed. Main remains unchanged.
- [x] Python dependency vulnerability scan — all three complete pinned/hash-locked requirement files (development, production and pip bootstrap) reported no known vulnerabilities using OSV after Pillow/pytesseract removal; see SECURITY_AUDIT.md.
- [x] Frontend Docker Trivy scan — zero findings.
- [ ] Backend Docker Trivy scan — NOT CLEAN: 95 HIGH and 1 CRITICAL package records (42 distinct HIGH CVE IDs; 40 affected HIGH IDs). Runtime hardening does not resolve the advisories; no user risk acceptance is recorded. Public backend-image publication is blocked.
\n

## Final local-launch verification addendum — 30 December 2026

This addendum supersedes earlier test counts and “not run” notes above where they conflict.

- [x] Backend pytest: 61 passed, 0 failed; five FAISS/SWIG deprecation warnings.
- [x] Ruff, Python compileall, Bandit and pip check passed.
- [x] Frontend TypeScript, ESLint, Vitest 5/5 and production Vite build passed; npm production audit 0 vulnerabilities.
- [x] Default Playwright: 5 passed, 5 skipped (live tests require explicit opt-in); explicit live Docker UI Playwright: 5 passed (dashboard, real Ollama citation, real Drive sync twice, 13-case chat matrix, Ollama-unavailable state).
- [x] Live UI RAG: all 13/13 assignment scenarios passed with real MiniLM embeddings, FAISS and Ollama llama3.2:3b.
- [x] Live Google Drive UI sync: two HTTP 200 runs; both discovered 15 files, skipped 4, reported 3 isolated processing failures (password-protected PDF, corrupt PDF, empty TXT), and created 0 chunks. The second run's mutation counters were all zero. Source Drive remains read-only.
- [x] Docker Compose: Apple Silicon images built; backend and frontend healthy; frontend bound only to 127.0.0.1:5175; backend port not published; API key injected by Nginx server-side; Ollama API not published.
- [x] Docker scanned-PDF OCR: actual scanned vendor agreement returned Kaveri Logistics and 45 days in the final container.
- [x] Docker persistence: backend restart restored healthy status and retained 15 documents, 8 indexed documents, 36 chunks and 36 FAISS vectors.
- [x] Backup / restore: pre-sync SQLite/FAISS archive extracted to a separate test volume; SQLite quick check ok, zero FK violations, 15 documents, 36 chunks, FAISS IndexIDMap2 dimension 384 / 36 vectors, exact vector-ID parity.
- [x] Post-sync Docker integrity: SQLite quick_check ok, zero FK violations, 15 documents, 36 chunks; FAISS 36 vectors and exact ID parity. FAISS SHA-256 unchanged pre/post sync; SQLite hash changed because sync-history rows were recorded.
- [x] Security scans: source Gitleaks 92 files / zero findings; full nine-commit history scan / zero findings after reviewed placeholder false-positive allowlist; pip-audit OSV on development, production and pip-bootstrap hash locks / no known vulnerabilities; npm production audit / zero vulnerabilities.
- [x] Fresh independent GitHub clone installation and clean-environment verification — hash-locked Python install, npm ci, 61 backend tests, 5 frontend tests, default Playwright 5/5, sample indexing 9 documents / 44 chunks, live browser answer/citation and restricted abstention, SQLite/FAISS parity and API-restart persistence passed. Drive remained intentionally unconfigured in the clean clone; live Drive UI sync was separately verified against the configured Docker launch.
- [ ] Reviewed PR merge, version tag and GitHub Release — pending final PR review and post-merge checks.
- [ ] Physical demo recording — pending user recording; script and privacy checklist are prepared in DEMO_GUIDE.md.

Docker data is separate from the native Mac data directory. Live UI tests did not write to Drive source files. The current local Docker UI is at http://127.0.0.1:5175 and is not publicly deployed. The backend Trivy exception remains local-only and must be rechecked before any broader deployment.


## Current completion status — 30 December 2026

- [x] Backend pytest — 70/70 passed (five SWIG deprecation warnings).
- [x] Ruff, compileall, pip check and Bandit — passed (Bandit zero findings).
- [x] Frontend TypeScript, ESLint, Vitest — 11/11 passed; production Vite build passed.
- [x] npm production audit — zero findings; pip-audit OSV on development/production/bootstrap locks — no known vulnerabilities.
- [x] Primary-worktree Playwright — 6/6 deterministic tests passed, including partial sync failure result; five opt-in live tests skipped.
- [x] Real MiniLM + FAISS + Ollama evaluation — 13/13 scenarios passed on an isolated snapshot of Docker application data.
- [x] OCR hardening — PDF size/page caps, bounded OCR worker and temp cleanup; six Docker OCR smoke checks passed.
- [x] Clean clone at audited commit 5126b592 — new locked Python environment/npm ci/sample extraction+index; 61 backend tests passed; 9 documents indexed, 44 chunks; source-cited answers and restricted abstention passed; restored data survived API restart.
- [x] Gitleaks final staged/tracked source scan — zero findings across 100 files; history scan — zero findings across all nine commits.
- [ ] Live Google Drive UI add/update/rename/delete acceptance — BLOCKED pending a disposable Drive test folder and interactive authorization as needed. Existing no-op/idempotence syncs do not satisfy this acceptance gate.
- [ ] Backend Docker Trivy — NOT CLEAN: 95 HIGH package records (93 affected, one fix-deferred, one stale/fixed) and one CRITICAL affected record; 42 distinct HIGH CVEs and one distinct CRITICAL CVE. User risk acceptance is pending. Do not publish the backend image.
- [x] Fresh clean clone and Docker build from final pushed commit 9c7e9e7 — install, tests, RAG Q&A, Docker Compose runtime, restart and citations verified; exact results in docs/VERIFICATION_REPORT.md.
- [ ] PR review/merge, post-merge main regression, tag/release — BLOCKED until mandatory gates pass and residual security risk is accepted/remediated.
- [ ] Final recording — pending user acceptance and user recording upload. No video was fabricated or recorded by the assistant.

## Final pushed-commit close-out — 31 December 2026

- [x] Exact final commit clean clone at 9c7e9e7: clean state, hash-locked Python installation, npm ci.
- [x] Backend pytest 70/70; Ruff; compileall; pip check; Bandit zero findings.
- [x] Frontend TypeScript, ESLint, Vitest 11/11, production build, npm production audit zero.
- [x] Gitleaks: 0 findings in 100 tracked files and 0 findings in 10-commit history.
- [x] Sample dataset: 16 discovered / 9 indexed / 4 skipped / 3 isolated per-file errors / 44 chunks.
- [x] Real Ollama/FAISS Q&A in clean clone: refund cited; Kaveri OCR cited; restricted content abstained.
- [x] Clean-clone backup and isolated restore: checksums, SQLite integrity/FK, FAISS vector ID parity; restored query passed.
- [x] Docker backend and frontend images built from exact final clean clone; Compose used new volume names and loopback-only frontend port 5185; backend internal-only and non-root/read-only.
- [x] Docker RAG tests and Chrome UI tests passed; backend restart retained 44 vectors and Kaveri page citation.
- [x] Final image Trivy frontend 0; backend still 1 CRITICAL / 95 HIGH package records. Do not publish backend image.
- [ ] Disposable Google Drive UI change-detection acceptance — BLOCKED pending user-designated test folder and any required OAuth/MFA.
- [ ] Residual Debian backend image risk — PENDING USER DECISION or supported security remediation. No acceptance is assumed.
- [ ] PR review/merge, main regression, version tag and GitHub Release — BLOCKED by the release gates above.
- [ ] Release-submission recording — BLOCKED; local technical preview only. User will provide the actual recording later.


## Latest Docker security remediation — 31 December 2026

This addendum supersedes the Debian backend Trivy status recorded in the preceding 30 December close-out. That scan describes the retired Debian image.

- [x] Backend base migrated to a digest-pinned Chainguard Wolfi image; Python 3.12.16, Tesseract 5.5.2, English OCR data and hash-locked Python dependencies retained.
- [x] Actual repository Dockerfile built successfully; runtime uses named nimbus UID/GID 999.
- [x] Current Trivy scan: one unfiltered HIGH setuptools metadata record marked fixed (70.3.0; fixed version 78.1.1); direct runtime inspection confirms setuptools 84.2.1 is installed.
- [x] Trivy scan excluding fixed records: 0 actionable CRITICAL/HIGH findings in Wolfi OS and Python package targets.
- [x] Exact repository-built image passed read-only/non-root/capability-restricted startup, health check, pip check, library imports and Tesseract English-language verification.
- [x] Authenticated API checks, Kaveri Logistics RAG citation, restricted-content abstention/403 and scanned vendor PDF OCR all passed on the repository-built image.
- [x] Untracked RAG_Key_Concepts.pdf remains untracked and excluded from the Docker build context.
- [ ] Live Google Drive UI add/update/rename/delete acceptance — BLOCKED pending a user-designated disposable Drive folder and any required OAuth/MFA.
- [ ] Independent PR review and required CI/check results — outstanding. Keep PR #1 Draft; do not merge or publish a release until the remaining gates pass.
