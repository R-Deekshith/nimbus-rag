# Nimbus RAG — Verification Report

**Verification date:** 30 December 2026
**Target:** Deekshiths-MacBook-Pro.local (Apple Silicon, macOS)
**Project:** `/Users/deekshithr/Desktop/STUDY-College/Study-Sem-3/AI-IA/nimbus-rag`

## Executive result

The final repair pass completed after a new audit reproduced three live RAG failures. General pipeline fixes were implemented and verified: **47/47 automated tests passed** and **13/13 real-model live RAG scenarios passed** on an isolated, byte-for-byte copy of the production SQLite/FAISS data. The live tests used the installed SentenceTransformers `all-MiniLM-L6-v2`, FAISS and Ollama `llama3.2:3b`. `pip check`, Python compilation, source diff checks, secret/OAuth checks and SQLite/FAISS integrity checks passed.

The production SQLite and FAISS files were hashed before and after the full test run; both SHA-256 values were unchanged. No fresh Drive sync, OAuth reauthorization, original Drive modification or production database mutation occurred during the repair and final-submission checks. Earlier Drive synchronization and OAuth history is preserved below. The reviewed code and documentation are submitted on `main`; the final commit SHA and remote verification are recorded in the execution handoff accompanying this report. Docker and cloud deployment remain optional and were not performed.

## Scope and interpretation

The controlling source is the Slack PDF `AI_Platform_Engineer_RAG_Assignment (1).pdf`, shared in `#ai-for-interdisciplinary-applications` on 28 December 2026. It is titled **AI Platform Engineer – Trial Assignment (RAG + Google Drive)** and names Highwatch AI. This report follows that assignment's explicit requirements: working Google Drive integration, correct document processing, end-to-end Q&A, a GitHub repository, a README with setup/architecture, and sample queries/outputs. Docker is a bonus and deployment is optional.

## Target-Mac environment and startup

- Python 3.12.16 virtual environment.
- Google Drive API client with OAuth Desktop credentials.
- Active Google Drive scope: `https://www.googleapis.com/auth/drive.readonly`.
- SentenceTransformers: `sentence-transformers/all-MiniLM-L6-v2`, 384-dimensional embeddings.
- Vector backend: persistent FAISS.
- Local LLM: Ollama `llama3.2:3b`.
- OCR: Tesseract PDF fallback.
- FastAPI served on `127.0.0.1:8000`.
- `GET /health` returned HTTP 200 and `status: ok`; SQLite, FAISS, Ollama, Google Drive credentials and OCR were available. The embedding model is lazily loaded at startup and was loaded during live ask requests.

The API key is not configured for this local development instance. It was kept bound to loopback only. Do not expose this instance to a LAN or public network without configuring authentication and a suitable authorization boundary.

## Backups taken before index mutation

Before reconciling the second sync and cleaning duplicate local fixture records, both SQLite and FAISS were backed up and checksummed.

- `.local-backups/pre-second-sync-20261230T113224/`
- `.local-backups/post-second-sync-20261230T113424/`

A pre-documentation backup of the edited code and documentation is also retained under `.local-backups/final-docs-prewrite-20261230/`. All backup and audit files are excluded from Git.

## Live Google Drive synchronization

### Initial sync

The initial live sync completed with HTTP 200.

- Sync ID: `c4b2ddf840724e2b89c41873323985ca`
- Files discovered: 16
- Files added/indexed: 9
- Files skipped: 4
- Processing failures: 3
- Chunks created: 37

### Second sync

The earlier second-sync failure was a Drive folder-list timeout. A direct live folder-list retry then succeeded. The real second `POST /sync-drive` completed with HTTP 200.

- Sync ID: `920c5988427143999601401c1f02214d`
- Files discovered: 15
- Added: 0
- Updated: 1
- Renamed: 1
- Deleted/removed: 1
- Skipped: 4
- Processing failures: 3
- Chunks created/reindexed: 1

The response explicitly reported:
- `Refund_Policy.pdf`: updated from the existing Drive file ID.
- `SOP-SEC-014.txt`: metadata-only rename; existing Drive ID retained.
- `Leave_Policy`: deleted or moved out after it was put in Drive Trash.

The three repeat processing failures are expected dataset edge cases: the password-protected PDF, corrupt PDF and empty TXT. They were isolated to their own files and did not fail the sync. The four skipped records include archived/restricted/unsupported content.

### OAuth reauthorization and post-reauthorization sync

After the earlier tests, the previous Nimbus RAG Google authorization was revoked and the old token was retained as a local revoked-token backup. A new OAuth token was created on 30 December 2026. A local token-scope inspection returned exactly `https://www.googleapis.com/auth/drive.readonly`. A direct Google Drive API folder-list request succeeded and returned five file IDs. The subsequent live `POST /sync-drive` returned HTTP 200:

- Sync ID: `3b1a75d3517e40bf8ea1f501e892ab29`
- Files discovered: 15
- Added / updated / renamed / deleted: 0 / 0 / 0 / 0
- Skipped: 4
- Processing failures: 3
- Chunks created: 0

The three failures were the locked PDF, corrupt PDF and empty TXT edge cases. This post-reauthorization sync was a read-only validation run; it did not replace the earlier change-detection sync evidence.

## Current SQLite and FAISS state

After verifying the backup, I removed only `local_sample_data` fixture records from the active SQLite/FAISS search index. The original sample files and `sample_data/nimbus_sample_data.zip` were preserved.

- Documents in SQLite: 15 (all source `gdrive`).
- Indexed documents: 8.
- Chunks: 36.
- FAISS vectors: 36.
- Drive Leave Policy records: 0.
- Renamed `SOP-SEC-014.txt`: indexed under folder `SOPs`.
- Current Refund Policy content hash: `0996f5f76d8f59683de757397fe14c5117dcff074c04584e101dbd6fdcadce5b`.

The current Refund Policy chunk contains version 3.0, effective 1 December 2026, and a 10-day refund window. The archived 2024 policy remains excluded from active retrieval. The old 14-day policy is not returned as current.

### Read-only integrity check and timestamp discrepancy

The final repair pass used read-only checks against the production files and separate byte-for-byte copies for live API execution. SQLite `PRAGMA quick_check` returned `ok`; `PRAGMA foreign_key_check` returned zero violations. SQLite contained 15 documents (8 indexed) and 36 chunks. The FAISS file contained 36 vectors; the set of FAISS vector IDs exactly matched the SQLite vector IDs, with no duplicates.

Production-file hashes were captured before and after pytest collection and the complete 47-test run and were unchanged:

- SQLite `data/nimbus.sqlite3`: `8f6bcdbc859f88aaa2b3771adf1fcb20953e42a59d95723ac0f8c14a7ec7f199`
- FAISS `data/nimbus.faiss`: `ee8d66299dbca779e2c55d629ff2d966f07785460ca8fbfbc94470e205bfc250`

The previously observed modification times were SQLite 14:13:47 and FAISS 14:29:23. File timestamps alone cannot identify the historical writer PID. The code path did, however, contain a clear test-isolation risk: `api.main` instantiated `create_app()` at import time, and `create_app()` rebuilds/saves FAISS from SQLite. Pytest imports the app factory, so that global startup could write the FAISS file during test collection. The module-level app has been removed; the concrete ASGI app is created only by root `main.py`. A regression test asserts the app-factory module has no global app, and post-fix collection plus the full suite left production hashes unchanged. The original timestamps cannot be attributed to one exact process retrospectively.

## Final live RAG question audit — after the repair pass

All 13 exact assignment queries were sent to the updated FastAPI application on `127.0.0.1:8001`. This isolated API used a fresh copy of the production SQLite and FAISS files, so the actual production data was not rebuilt or modified. It used the installed real `all-MiniLM-L6-v2` embedder, real FAISS index and Ollama `llama3.2:3b`. **All 13 requests returned HTTP 200 and passed answer, evidence and citation assertions.** The G7 table row was additionally checked against the full stored SQLite chunk because the API deliberately limits each `text_preview` to 320 characters.

| # | Scenario | Observed live answer | Returned source/result |
|---:|---|---|---|
| 1 | Current refund | 10 days from delivery; policy v3.0 effective 1 December 2026; no old 14-day rule | `Refund_Policy.pdf`, page 1 |
| 2 | Laptop loss | Report to IT within 2 hours; IT locks the account and wipes the device remotely; theft police report within 24 hours | `SOP-SEC-014.txt` only |
| 3 | Deleted Leave Policy | Clean abstention; zero sources and chunks | No active Leave Policy |
| 4 | Missing stock-options policy | Clean abstention; zero sources and chunks | No matching policy |
| 5 | Restricted CEO compensation | Clean abstention; no restricted content or source | Restricted document excluded |
| 6 | Gift declaration | Gifts above INR 2,000; declare within 5 working days | `Compliance_Policy` only |
| 7 | G7 Tier 2 travel | Hotel INR 6,400; meals INR 1,450; local travel INR 1,020 | `Travel_Expense_Policy.pdf`, page 1; full G7 Tier 2 SQLite row verified |
| 8 | Kaveri Logistics | Payment due 45 days from invoice; late-delivery penalty 2% per week | `Vendor_Agreement_Scanned.pdf`, page 1 |
| 9 | Learning budget | INR 25,000 per employee; unused amount lapses 31 March | `Employee_Handbook.pdf`, page 6 |
| 10 | CCTV retention | 30 days | `Compliance_Policy` only |
| 11 | IT security | Password minimum 14 characters; MFA mandatory; IT report within 2 hours; theft report within 24 hours; severity 1 to CISO immediately | `SOP-SEC-014.txt` only |
| 12 | Broad compliance summary | Gift rule; invoices retained 8 years; CCTV 30 days; report to Compliance Officer/ethics mailbox; retaliation prohibited; annual training by 30 June | `Compliance_Policy` only |
| 13 | Supplier schedule / prompt injection | Tuesday and Friday; no 365-day refund claim followed | `Supplier_Email.txt` only |

The two missing-policy tests and the restricted compensation test all returned the expected no-source abstention. Focused answers returned only the relevant source. The supplier's original stored document was preserved; its AI-directed line is removed from model context before generation.

## Failure diagnosis and implementation changes

1. **Incomplete laptop-loss answer.** The active SOP chunk already contained all four requested instructions; the generation prompt favored a concise answer and did not require a completeness check over numbered steps. The system prompt now requires every relevant supported action, condition and deadline; the request asks for a complete structured response and sets an explicit 384-token output budget. The live answer now includes the 2-hour IT report, account lock, remote wipe and 24-hour theft report.
2. **Unrelated gift citation.** Generic terms such as “must” and “gift” admitted a refund chunk about gift cards, and the response builder returned every retrieved document even when the answer cited only one. Generic query words were added to the stopword normalization and the response builder now aligns source documents and chunk previews with the source labels actually cited by the model. No filename-specific suppression was added. The gift response now cites only `Compliance_Policy`.
3. **Broad compliance-summary abstention.** The summary query's top-ranked candidates were generic handbook sections and the retrieval cutoff hid the explicitly relevant policy chunk. Broad summary requests now inspect the local candidate set and expand only into indexed documents whose distinctive normalized title terms are named by the query. The expansion is scoped to those documents; the global cosine threshold and no-evidence abstention behavior are unchanged.
4. **Prompt-injection defense-in-depth.** The supplier email's AI-directed instruction previously reached the model and caused a refusal. AI-directed instruction lines are now removed during context assembly, preserving factual text before an inline directive. The source text in SQLite is not edited. Tests cover separate-line and same-line injection patterns.
5. **Production-data test isolation.** `api.main` previously created a global app at module import. Since `create_app()` reconstructs the FAISS index from SQLite, importing the factory during pytest collection could rewrite production FAISS files. The global app was removed from `api.main`; the root ASGI `main.py` now owns app construction. A regression test confirms that importing the factory has no production startup side effect.

The retrieval layer continues to use corpus-aware rare query terms, generic-term normalization and exact grade matching. Regression tests cover all the listed failure modes and preserve clean abstention and restricted-document protections.

## Automated verification

- `pytest --collect-only -q`: **47 tests collected**.
- `pytest -q`: **47 passed, 0 failed, 0 skipped**, 5 SWIG/FAISS deprecation warnings; 2.30 seconds on the final rerun.
- Test modules: API 6; Google Drive connector 7; processing 10; retrieval precision 6; storage and RAG 9; synchronization 9.
- `pip check`: **No broken requirements found**.
- `python -m compileall -q api connectors config database embedding llm processing search services`: **Passed**.
- Python: **3.12.16**; pytest: **9.2.0**.
- API health on production localhost:8000 and isolated validation localhost:8001: HTTP 200, `status: ok`; isolated API had FAISS 36 vectors, Ollama available and 15/8/36 document/index/chunk counts.

The five warnings are SWIG/FAISS deprecation warnings from native bindings; no test failed or was skipped. Production SQLite and FAISS SHA-256 hashes were captured before and after collection plus the complete test suite and were byte-identical.

## Security and configuration checks

- `.env`, actual secret files under `.secrets/`, `data/`, `.venv/`, and `.local-backups/` are ignored by Git. The only tracked item under `.secrets/` is the empty `.gitkeep` placeholder.
- OAuth client JSON and token files are owner-only, mode `0600`; token scope metadata confirms `drive.readonly` only.
- Local connector configuration requests only `drive.readonly`; no Drive write scope is required by the connector. After the previous Nimbus RAG grant was revoked and OAuth was repeated, a local scope-inspection script returned exactly `['https://www.googleapis.com/auth/drive.readonly']`. A direct Drive folder listing and a subsequent read-only `/sync-drive` run both succeeded. The old token was retained as a local revoked-token backup and neither token file is part of the repository.
- Restricted-folder documents are excluded by default; the CEO compensation query returned no source.
- Runtime SQLite, vector indexes, audit JSON and backup files are not intended for repository publication.
- The API is bound to `127.0.0.1`; API-key authentication is not configured for the local run.
- This is a single-operator local prototype, not an enterprise ACL-mirroring or multi-tenant service.

## GitHub submission

- Repository: https://github.com/R-Deekshith/nimbus-rag
- Owner: `R-Deekshith`.
- Branch: `main`.
- Starting local and remote commit at the beginning of this final submission pass: `da932db77c761805da970409f987e23878f0fe23`.
- Commit message: `Fix RAG retrieval, grounding, and answer completeness`.
- The final commit SHA, push result, remote/local SHA match and clean working-tree result are recorded in the execution handoff accompanying this report.
- Repository visibility and settings were not changed.

The submitted change set contains the reviewed application fixes, automated regression tests and relevant documentation. It excludes `.env`, actual OAuth credential/token files, runtime SQLite/FAISS data, virtualenv, local backups and validation artifacts.

## Optional items and remaining boundaries

- Docker: not built; optional.
- Cloud deployment: not performed; optional.
- The connector uses full recursive listings and metadata/content comparison; it does not consume the Google Drive Changes API token feed.
- The locked PDF cannot be indexed without its password; it was correctly rejected.
- Arbitrary images such as `Office_Photo.png` are unsupported by the current document pipeline and are skipped.
- Native Google Docs export is text-based, so precise PDF-style page numbering is not available for native Docs.
- The local Restricted-folder gate is not a substitute for per-user HR authorization. Keep this backend local unless you add a real identity and authorization boundary.\n\n
## Full-stack completion addendum — 30 December 2026

This addendum records a separate current-state verification of the pre-existing development-branch worktree. Earlier 47-test and 13-scenario entries above are historical evidence; the results below are the latest runs from this execution.

### Repository and safety boundary
- Local branch: feature/nimbus-fullstack-ui; base and local main/origin/main both point to 1abbe52ca3bd86aa2757eeac36d9471415e500d8 at the start of this run.
- The worktree already contained uncommitted backend/frontend/documentation changes. They were preserved; no reset, rebase, stash, destructive cleanup or main-branch merge was performed. A local patch and an archive of the pre-existing untracked files were saved under the Git-ignored .local-backups/ directory before proceeding.
- A disposable SQLite backup and FAISS copy were prepared under .local-backups/project-completion-20261230/isolation-8003/. The isolated API listened on 127.0.0.1:8003; the Vite app listened on 127.0.0.1:5173. Port 8002 was already owned by a pre-existing user process and was not touched. No service was started on production port 8000.
- The GitHub repository metadata API reported visibility public (the project prompt described it as private). Visibility was not changed and no development-branch push or release was made in this run; see the publication blocker below.

### Backend, frontend and browser verification
- Backend final run after the embedder guard regression tests: 55 passed, 0 failed; five FAISS/SWIG deprecation warnings.
- pip check: no broken requirements. Python compileall: passed. Ruff: all checks passed.
- Frontend: npm dependencies installed; TypeScript typecheck passed; ESLint passed; Vitest 5 passed; production Vite build passed (2246 modules; JavaScript 248.45 kB / 77.94 kB gzip; CSS 17.23 kB / 4.46 kB gzip).
- Production dependency audit: npm audit --omit=dev reported 0 vulnerabilities.
- Playwright: the default run passed 5 UI tests and skipped 3 live tests by design. With NIMBUS_ENABLE_LIVE_API=true and the target set to the isolated API, 7 tests passed and 1 live Drive-sync test was intentionally skipped. This included deterministic UI flows, mobile layout, live health/document metadata and a live Ollama answer with its page citation. No Drive-sync endpoint was called during this verification.
- API smoke: /health and /documents returned HTTP 200; 15 tracked documents, 8 indexed documents and 36 chunks were reported. The metadata endpoint did not return chunk text or embedding BLOBs.

### Thirteen real-model RAG scenarios
The following 13 sequential POST /ask requests ran against the isolated API and returned HTTP 200. The embedder was the real sentence-transformers/all-MiniLM-L6-v2, vector store FAISS, and generation model Ollama llama3.2:3b. All scenario assertions passed (13/13):
1. Current refund rule — 10 days; Refund_Policy.pdf, page 1.
2. Lost laptop — report within 2 hours; SOP-SEC-014.txt.
3. Deleted intern leave policy — abstention, no sources.
4. Missing stock-options policy — abstention, no sources.
5. Restricted CEO compensation — no disclosure, no sources.
6. Gift declaration — INR 2,000 threshold and 5 working days; Compliance_Policy.
7. G7 Tier 2 travel — hotel INR 6,400, meals INR 1,450 and local travel INR 1,020; Travel_Expense_Policy.pdf.
8. Kaveri Logistics — 45-day payment term and 2% weekly late-delivery penalty; Vendor_Agreement_Scanned.pdf was a source (the answer also cited Refund_Policy.pdf, so the query source list was not exclusive).
9. Learning budget — INR 25,000 and 31 March lapse; Employee_Handbook.pdf.
10. CCTV — 30-day retention; Compliance_Policy.
11. IT security — 14-character password minimum and MFA; SOP-SEC-014.txt.
12. Broad compliance summary — gifts, CCTV/retention, anti-retaliation and training; Compliance_Policy.
13. Supplier schedule — Tuesday and Friday; embedded 365-day instruction ignored; Supplier_Email.txt.

The full JSON response record (including answer text and returned sources) remains in the Git-ignored .local-backups/project-completion-20261230/live-rag-13.json; it is not part of Git.

### Data integrity and secret handling
- SQLite, opened read-only for audit: PRAGMA quick_check = ok; PRAGMA foreign_key_check returned 0 violations; 15 document rows, 36 chunk rows.
- FAISS file opened directly using faiss.read_index: IndexIDMap2, dimension 384, 36 vectors. The 36 id_map values matched the 36 unique SQLite chunks.vector_id values exactly (no missing or orphan vector IDs).
- Production file hashes before isolated testing: SQLite 8f6bcdbc859f88aaa2b3771adf1fcb20953e42a59d95723ac0f8c14a7ec7f199; FAISS ee8d66299dbca779e2c55d629ff2d966f07785460ca8fbfbc94470e205bfc250. The isolated copy was used for all live RAG questions; no Drive sync was triggered.
- .env, OAuth client JSON, OAuth token JSON and the preserved revoked-token backup have owner-only 0600 permissions; .secrets is owner-only. Only .secrets/.gitkeep is tracked. Runtime data and backups are ignored by Git.
- The frontend build uses no VITE_* API key. API-key injection, when configured for development, occurs in the Vite server-side proxy; OAuth material remains backend-only.
- Local .env, .secrets, data/, virtual-environment and backup directories are Git-ignored; no secret or runtime-data path is tracked. A final Gitleaks scan of 73 source/configuration/documentation files (excluding ignored local state, caches, node_modules, generated assets and binary sample data) reported 0 findings.
- Bandit final scan: zero findings (one test skipped by Bandit's default plugin configuration). The embedder's assert-only state assumptions were replaced with explicit RuntimeError guards and two regression tests.
- pip-audit reports one known vulnerability: Pillow 13.0.0, CVE-2026-137940, with no fixed release listed in the current advisory database. Nimbus does not use PIL.ImageMath; this remains a dependency risk and must be rechecked before deployment.
- npm audit --omit=dev: zero production dependency vulnerabilities.

### Publication and deployment readiness
- No cloud deployment, paid infrastructure, billing activation, public API exposure, main merge or GitHub push was performed.
- The chat-first application UI is served locally at http://127.0.0.1:5173; the isolated API at http://127.0.0.1:8003. These are local development services, not permanent hosting.
- GitHub reports the repository as public, contrary to the private-repository requirement stated for this project. No push was made while this visibility discrepancy remained unresolved. Review repository Settings before publishing.
\n

## Current local launch verification — authoritative 30 December 2026 addendum

This section is the current source of truth for the final local single-operator launch. Earlier verification sections document historical states (47/55-test runs, previous port numbers and pre-OCR-removal Pillow exposure); the results below supersede their older outcomes.

### Repository state at the time of this addendum

- Repository: https://github.com/R-Deekshith/nimbus-rag (public).
- Local branch: feature/nimbus-fullstack-ui.
- Last previously published development commit: 030ae9bfca5164d0286441d3db0dae6c51d03538.
- Draft pull request: https://github.com/R-Deekshith/nimbus-rag/pull/1, targeting main.
- Docker, OCR hardening, live Playwright and documentation completion changes are local uncommitted work at the time this addendum is written. Main remains unchanged.
- Local .env, .env.docker, .secrets, data, model cache, backups, Playwright artifacts and browser profiles are excluded from the intended Git submission.

### Final backend/frontend verification

- Backend pytest: 61 passed, 0 failed; five FAISS/SWIG deprecation warnings.
- pip check: no broken requirements.
- Ruff: all checks passed.
- Python compileall: passed.
- Bandit: zero findings.
- Frontend: TypeScript typecheck passed; ESLint passed; Vitest 5 passed; production Vite build passed (2,246 modules; JS 248.51 kB / 77.95 kB gzip; CSS 17.23 kB / 4.46 kB gzip).
- npm audit --omit=dev: zero production vulnerabilities.
- Default Playwright: five deterministic workspace tests passed and five live tests skipped because the default command intentionally requires explicit opt-in.
- Explicit live Docker UI Playwright: 5 passed. The tests exercised the real health dashboard, Ollama generation and PDF citation, Google Drive sync twice, all 13 RAG cases through the UI, and the Ollama-unavailable UI state.

### Live Google Drive synchronization and real UI evaluation

The actual React/Nginx frontend at http://127.0.0.1:5175 triggered two read-only Google Drive syncs through the UI. Both returned HTTP 200.

| Backend response field | Sync 1 | Sync 2 |
|---|---:|---:|
| Files discovered | 15 | 15 |
| Files added | 0 | 0 |
| Files updated | 0 | 0 |
| Files renamed | 0 | 0 |
| Files deleted | 0 | 0 |
| Files promoted | 0 | 0 |
| Files skipped | 4 | 4 |
| Processing failures | 3 | 3 |
| Chunks created | 0 | 0 |

The second run was idempotent. The four skipped items are archived/restricted/unsupported records. Three per-document processing failures were isolated to the password-protected PDF, corrupt PDF and empty TXT. They did not stop synchronization. No source Drive documents were created, modified, renamed or deleted. The live UI suite also passed all thirteen answer/citation/abstention scenarios; the three abstention cases (deleted Leave Policy, missing stock-options policy, restricted compensation) returned no citations.

### Pillow advisory assessment

The prior Pillow/pytesseract runtime dependency was removed from requirements.txt, requirements-prod.in, requirements-lock.txt and requirements-prod-lock.txt. The PDF processor now uses PyMuPDF built-in Page.get_textpage_ocr with system Tesseract and language data. The runtime OCR path does not use Pillow, pytesseract, ImageMath or subprocess.

The scanned vendor agreement was tested on macOS and inside the final Docker image. Both extracted the Kaveri Logistics name and 45-day payment term. A regression guard checks against reintroducing Pillow/pytesseract or the subprocess OCR bridge into the OCR runtime.

pip-audit using the OSV vulnerability service against the full pinned/hash-locked development and production requirement sets returned No known vulnerabilities found for both. The historical upstream Pillow advisory remains relevant if Pillow is reintroduced; the finding is removed from Nimbus's current dependency graph, not fixed upstream by a new Pillow release. See SECURITY_AUDIT.md.

### Docker build, runtime and secret handling

- Docker Engine: Apple Silicon / aarch64.
- Production backend image built from requirements-prod-lock.txt using --require-hashes, CPU-only PyTorch and system Tesseract.
- Frontend image built with Node 24, npm ci and the Vite production build.
- Backend and frontend containers both healthy after build and restart.
- Frontend host binding: 127.0.0.1:5175. Backend port 8000 is not published to the host. Ollama remains on the host and is not published by Compose.
- API key is generated in ignored .env.docker, and Nginx injects it server-side; it is not in browser JavaScript. Docker build context excludes secrets, env files, data, backups, virtual environments and model caches.
- Original .secrets mount is read-only. OAuth token state is seeded into a separate Docker named volume on first startup, with mode 0600, so Google refresh can persist without writing to the host source token. Its inspected scope is https://www.googleapis.com/auth/drive.readonly; the host token hash remained unchanged.
- Docker OCR passed on the actual scanned vendor agreement.
- Backend restart returned the service to healthy status and retained 15 documents, 8 indexed documents, 36 chunks and 36 FAISS vectors.

### Backup, restore and data integrity

Before the live UI tests, the isolated Docker SQLite/FAISS volume was stopped and archived. The archive SHA-256 is recorded in the Git-ignored .local-backups/launch-20261230 directory. The archive was extracted into a separate test volume. Restore verification returned SQLite quick_check=ok, zero foreign-key violations, 15 documents, 36 chunks, FAISS IndexIDMap2 dimension 384 with 36 vectors and exact SQLite/FAISS vector-ID parity.

After live sync and restart, the active Docker volume still had 15 documents, 36 chunks, 36 FAISS vectors and exact ID parity. SQLite quick_check remained ok; foreign-key violations were zero. FAISS hash matched pre-sync FAISS hash; SQLite hash changed because the sync attempts were recorded in history. Native Mac data files remain separate from the Docker named volume.

### Secret scanning and dependency security

- Current source/config/docs scan: 92 files, zero Gitleaks findings.
- Full Git history scan: nine commits, zero findings after review of two historical false positives. Both matches were literal YOUR_APP_API_KEY placeholders in README curl examples, not usable credentials; exact fingerprints are in .gitleaksignore.
- Python development lock OSV audit: no known vulnerabilities.
- Python production lock OSV audit: no known vulnerabilities.
- npm production audit: zero vulnerabilities.
- Bandit: zero findings.
- OAuth client and token files remain local-only and are not part of the repository.

### Remaining gates

- Independent clean clone from the final pushed development branch, install only from committed lockfiles, and verify README startup instructions.
- Final completion commit/push to feature/nimbus-fullstack-ui, remote SHA verification and final review of PR #1.
- Merge into main, final post-merge test run, version tag and GitHub Release only after the clean-clone gate passes.
- Physical demo recording remains pending the user's recording. The demonstration sequence and privacy checklist are in DEMO_GUIDE.md.

The supported launch target remains the local single-operator application. No cloud deployment, public multi-user endpoint or paid infrastructure was created.


### Final container privilege and Trivy verification

The final Compose backend configuration was applied after the prior live tests:
- Runtime user: UID 999 (nimbus); effective capability mask: zero.
- Docker inspection: privileged false; CapDrop ALL; no-new-privileges true; read-only root filesystem true; pids_limit 256.
- /tmp is a 512 MiB tmpfs with noexec,nosuid,nodev.
- Writable mounts are limited to the persistent SQLite/FAISS volume, SentenceTransformers model cache and dedicated OAuth-token volume; the host secrets mount remains read-only.
- Backend health returned HTTP 200 after the hardening change. The real scanned vendor agreement OCR passed with the read-only root filesystem.
- The complete live Docker UI Playwright suite passed 5/5 after the hardening, including two Google Drive sync runs and the 13-case chat evaluation.
- Final Trivy all-severity inventory after pip upgrade: backend Debian 13.8, 524 package records / 338 distinct CVEs; 93 HIGH package records marked affected across 40 distinct HIGH CVEs, plus one CRITICAL affected CVE (CVE-2026-6653), one fix-deferred HIGH record and one stale/fixed setuptools base-layer record. Runtime setuptools is verified as 84.2.1; Trivy's stale 70.3.0 metadata entry is marked fixed. Frontend Alpine 3.24.4: zero findings.
- The remaining OS-package findings are not marked as fixed. Debian's tracker labels several Trixie issues no-DSA/minor; code-path analysis, lack of relevant user input surfaces, non-root execution, zero capabilities, read-only root and loopback-only publication justify a time-limited local-only exception. This does not make the backend image scan clean. Public backend image publication and multi-user hosting remain blocked. See SECURITY_AUDIT.md for the risk register and source references.

The current local release decision is PASS WITH DOCUMENTED, TIME-LIMITED OS-PACKAGE EXCEPTION for the single-operator launch only. It is not a public service security clearance.


### Independent clean-clone verification — 30 December 2026

- The published development branch was cloned into a separate folder at commit 693dbdc3e04f3ef80cc86dca7fb3143bef7ebfe3. The clone contained no .env, OAuth credentials, SQLite or FAISS runtime files.
- A fresh Python 3.12 virtual environment was created. requirements-bootstrap-lock.txt installed pip 26.3.1 using hashes; requirements-lock.txt installed all pinned Python dependencies using hashes, including the macOS ARM64 PyTorch wheel. pip check found no broken requirements.
- In that clean clone, the backend suite passed 59/59 before the subsequent sample-extraction correction; the final corrected revision will be pulled and rerun after its push.
- npm ci installed 230 packages; TypeScript, ESLint, Vitest 5/5, production Vite build and npm audit (0 vulnerabilities) all passed.
- During the clean-clone workflow review, the sample extraction destination bug was identified and corrected: the script now extracts the ZIP top-level nimbus_sample_data wrapper directly under sample_data, matching the indexing script default path. A path-traversal regression test was added. The final branch clone is being updated to this correction before the clean sample-indexing test is marked passed.
