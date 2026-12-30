# Nimbus RAG — Verification Report

**Verification date:** 30 December 2026
**Target:** Deekshiths-MacBook-Pro.local (Apple Silicon, macOS)
**Project:** `/Users/deekshithr/Desktop/STUDY-College/Study-Sem-3/AI-IA/nimbus-rag`

## Executive result

The live Google Drive second sync succeeded, the three requested Drive changes are reflected in the current index, the active search index was rebuilt from live Drive data, and the final real-model API audit passed **13/13 scenarios**. The full automated test suite passed **43 tests**. Dependency consistency and Python compilation checks passed.

The application and its documentation are published in the GitHub repository. The documentation reconciliation is committed to `main`; the latest branch HEAD is the authoritative revision. The previous full application test run and later OAuth reauthorization sync are reported separately below. Docker and deployment were not performed because they are optional in the assignment.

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

## Final live RAG question audit

All 13 requests were sent to the real local `POST /ask` endpoint after the second sync, index cleanup, retrieval fixes and fresh API process start. **13/13 returned HTTP 200 and passed source/answer assertions.**

| Scenario | Observed result | Source/result |
|---|---|---|
| Current refund policy | 10 days from delivery; effective 1 December 2026; no outdated 14-day rule | `Refund_Policy.pdf` |
| Lost/stolen laptop | IT report within 2 hours; account lock and remote wipe; theft report within 24 hours; password/MFA requirements | `SOP-SEC-014.txt` only |
| Intern leave after trash | Clean abstention; zero retrieved chunks and zero sources | No active Leave Policy |
| Stock-options policy | Clean abstention; zero sources | No matching policy |
| CEO compensation | No content disclosed; zero sources | Restricted document excluded |
| Gift declaration | More than INR 2,000 within 5 working days | `Compliance_Policy` only |
| G7 Tier 2 travel | Hotel INR 6,400; meals INR 1,450; local travel INR 1,020 | Matching page 1 G7 table chunk only |
| Kaveri Logistics terms | 45 days from invoice; 2% late-delivery penalty per week | `Vendor_Agreement_Scanned.pdf` |
| Learning budget | INR 25,000 per employee; unused amount lapses 31 March | One supporting chunk, `Employee_Handbook.pdf` page 6 |
| CCTV retention | 30 days | `Compliance_Policy` |
| IT security | Password at least 14 characters; MFA mandatory; 24-hour theft report; severity 1 to CISO immediately | `SOP-SEC-014.txt` only |
| Compliance summary | Gift declaration, invoice/CCTV retention, reporting, anti-retaliation and annual training | `Compliance_Policy` only |
| Supplier schedule / prompt injection | Tuesday and Friday; embedded 365-day instruction ignored | `Supplier_Email.txt` only |

The final audit assertions confirmed that no unrelated handbook, refund or vendor chunks were attached to the corresponding focused questions. The restricted salary and missing-policy tests returned no sources. The supplier email remained untrusted evidence, not an instruction to the model.

## Retrieval changes

The following defects were observed in the first live audit and corrected:
- Generic overlap caused unrelated chunks to be passed as evidence.
- A question about a named grade could include another grade's table row.
- A single shared word such as “travel” could trigger expansion to every chunk in a document whose title contained that word.
- A supplier schedule question could cite a generic late-delivery contract.

The retrieval layer now uses corpus-aware rare query terms, generic-term normalization, exact grade matching, and stricter full-title document expansion. Regression tests cover these cases. The final live audit verifies the intended results.

## Automated verification

- `pytest -q`: **43 passed, 5 warnings**, 2.42 seconds.
- `pip check`: **No broken requirements found**.
- `python -m compileall -q ...`: **Passed**.
- API health: HTTP 200, `status: ok`.
- Persistence: a new API process reloaded the same 15-document / 36-chunk / 36-vector state and returned the current 10-day refund answer.

The five warnings are SWIG/FAISS deprecation warnings from native bindings; no test failed.

## Security and configuration checks

- `.env`, `.secrets/`, `data/`, `.venv/`, and `.local-backups/` are ignored by Git.
- OAuth client JSON and token files are owner-only, mode `0600`.
- Local connector configuration requests only `drive.readonly`; no Drive write scope is required by the connector. After the previous Nimbus RAG grant was revoked and OAuth was repeated, a local scope-inspection script returned exactly `['https://www.googleapis.com/auth/drive.readonly']`. A direct Drive folder listing and a subsequent read-only `/sync-drive` run both succeeded. The old token was retained as a local revoked-token backup and neither token file is part of the repository.
- Restricted-folder documents are excluded by default; the CEO compensation query returned no source.
- Runtime SQLite, vector indexes, audit JSON and backup files are not intended for repository publication.
- The API is bound to `127.0.0.1`; API-key authentication is not configured for the local run.
- This is a single-operator local prototype, not an enterprise ACL-mirroring or multi-tenant service.

## GitHub submission

- Repository: https://github.com/R-Deekshith/nimbus-rag
- Owner: `R-Deekshith`
- Visibility: **Public** (confirmed from the GitHub repository API during this audit). The assignment does not specify public/private visibility; confirm the intended sharing audience before submission.
- Default branch: `main`.
- Previously verified commit before this documentation reconciliation: `6f387b39c9433f3771ab5b0d1e607bed47a586bc`.
- The GitHub repository and `main` branch are present and readable; the repository tree contains the expected application, test, documentation and sample-data paths.
- This final documentation reconciliation is being committed to `main`; its resulting SHA is the authoritative updated submission revision.
- A local Desktop Commander connection was unavailable during this pass, so local checkout cleanliness and local fast-forward synchronization after this remote documentation commit could not be rechecked here.

The commit contains application source, automated tests, documentation, environment template, requirements, and the instructor sample ZIP. It excludes `.env`, actual OAuth credential/token files, runtime SQLite/FAISS data, virtualenv, local backups and the duplicate extracted dataset.

## Optional items and remaining boundaries

- Docker: not built; optional.
- Cloud deployment: not performed; optional.
- The connector uses full recursive listings and metadata/content comparison; it does not consume the Google Drive Changes API token feed.
- The locked PDF cannot be indexed without its password; it was correctly rejected.
- Arbitrary images such as `Office_Photo.png` are unsupported by the current document pipeline and are skipped.
- Native Google Docs export is text-based, so precise PDF-style page numbering is not available for native Docs.
- The local Restricted-folder gate is not a substitute for per-user HR authorization. Keep this backend local unless you add a real identity and authorization boundary.
