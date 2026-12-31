# Nimbus RAG — Google Drive Setup and Safe Acceptance

## Authorization model

Nimbus uses Google Drive API v3 with read-only scope:

    https://www.googleapis.com/auth/drive.readonly

The connector lists and downloads supported files, exports native Google Docs as text and updates only its own SQLite/FAISS index. It does not upload, rename, move, trash or edit Google Drive source documents. OAuth client JSON and token JSON belong in the backend-only .secrets/ directory and must never be committed or placed in browser VITE_ variables.

For native-host authorization, place the OAuth Desktop client JSON at the path documented by .env.example, then run:

    python scripts/authorize_google_drive.py

Complete Google's browser sign-in and consent/MFA flow. Verify the resulting token has only drive.readonly scope. Do not paste credentials, token contents, private folder IDs or account identifiers into a chat or issue.

For Docker, use docs/DOCKER.md; the original secret mount is read-only and refreshed token state persists in a separate named volume.

## Designate a disposable test folder

Before testing change detection, create or designate a disposable Google Drive folder containing only test fixtures. Do not use the live source folder or personal/college documents. Configure its folder ID in the backend environment. The operator must confirm that the folder has no unrelated documents.

Sync is read-only against Drive; add/update/rename/delete test events must be performed manually in the disposable folder by its owner. Nimbus should then reflect the detected additions, updates, metadata rename/move and deletion in its local database/index.

## Required acceptance sequence

1. Initial sync — add one disposable text/PDF fixture and verify it is indexed.
2. Update — edit the same Drive file while preserving its ID; sync and verify old chunks are replaced and new content is retrievable.
3. Rename or move — rename/move the same file; sync and verify metadata/folder path changes without duplicate chunks.
4. Delete — move the disposable file to Trash or remove it from the test folder; sync and verify its DB chunks and FAISS IDs are removed.
5. Restricted exclusion — add a test-only restricted fixture in a designated restricted subfolder and verify it is excluded by default.
6. Corrupt/locked/empty fixtures — verify each failure is isolated and other files complete.
7. Verify completion response, result counters, sync history and a second idempotent sync.
8. Compare SQLite document/chunk records and FAISS vector IDs before and after.

Do not execute this acceptance flow until a test-folder ID and any required interactive OAuth authorization are available. No live Drive add/update/rename/delete UI acceptance was executed in the 30 December 2026 release run; it remains a pending release gate.
