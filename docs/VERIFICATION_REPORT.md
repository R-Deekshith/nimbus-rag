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
- The local Restricted-folder gate is not a substitute for per-user HR authorization. Keep this backend local unless you add a real identity and authorization boundary.
