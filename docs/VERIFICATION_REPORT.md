# Nimbus RAG — Verification Report

**Verification date:** 30 December 2026
**Target:** Deekshiths-MacBook-Pro.local (Apple Silicon, macOS)
**Project:** `/Users/deekshithr/Desktop/STUDY-College/Study-Sem-3/AI-IA/nimbus-rag`

## Executive result

The live Google Drive second sync succeeded, the three requested Drive changes are reflected in the current index, the active search index was rebuilt from live Drive data, and the final real-model API audit passed **13/13 scenarios**. The full automated test suite passed **43 tests**. Dependency consistency and Python compilation checks passed.

GitHub publication is the final submission step and is recorded below only after the remote commit is confirmed. Docker and deployment were not performed because they are optional in the Nimbus project documentation.

## Scope and interpretation

The Nimbus README identifies this as the Highwatch AI Platform Engineer trial assignment for a local RAG + Google Drive backend. The Nimbus project directory did not contain the original assignment PDF. A PDF found in the sibling `RAG based AI-tutor` folder describes a separate image-enabled AI tutor application; it was not treated as a Nimbus requirement. This report follows the Nimbus README and the Nimbus-specific execution brief supplied for this audit.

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
- Local connector configuration now requests only `drive.readonly`; no Drive write scope is required by the connector. However, inspection of the existing local OAuth token metadata shows it still records the earlier `drive.file` grant alongside `drive.readonly`. All connector operations executed during this audit were read-only, but the account-level grant itself has not yet been narrowed. Revoke the previous app grant in Google Account security settings and re-run the local OAuth flow to consent to `drive.readonly` only before claiming the stored grant is least-privilege.
- Restricted-folder documents are excluded by default; the CEO compensation query returned no source.
- Runtime SQLite, vector indexes, audit JSON and backup files are not intended for repository publication.
- The API is bound to `127.0.0.1`; API-key authentication is not configured for the local run.
- This is a single-operator local prototype, not an enterprise ACL-mirroring or multi-tenant service.

## GitHub submission

- Repository: https://github.com/R-Deekshith/nimbus-rag
- Owner: `R-Deekshith`
- Visibility: **Private** (confirmed through GitHub API).
- Default branch: `main`.
- Commit: `29c1fbf19dcea27b8ff6d835e10b684eb895dc81`.
- Initial push: successful; `main` tracks `origin/main`.
- Staged and committed files: 51.
- Remote Git tree: 66 entries, including directory nodes; all 51 committed files are present.
- Final staged-content scan: no forbidden secret/runtime paths or API-key/private-key patterns.
- Local worktree: clean after push.

The commit contains application source, automated tests, documentation, environment template, requirements, and the instructor sample ZIP. It excludes `.env`, actual OAuth credential/token files, runtime SQLite/FAISS data, virtualenv, local backups and the duplicate extracted dataset.

## Optional items and remaining boundaries

- Docker: not built; optional.
- Cloud deployment: not performed; optional.
- The connector uses full recursive listings and metadata/content comparison; it does not consume the Google Drive Changes API token feed.
- The locked PDF cannot be indexed without its password; it was correctly rejected.
- Arbitrary images such as `Office_Photo.png` are unsupported by the current document pipeline and are skipped.
- Native Google Docs export is text-based, so precise PDF-style page numbering is not available for native Docs.
- The local Restricted-folder gate is not a substitute for per-user HR authorization. Keep this backend local unless you add a real identity and authorization boundary.
