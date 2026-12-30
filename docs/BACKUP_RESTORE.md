# Nimbus RAG — Backup and Restore

## Files that form one consistent backup

- SQLite database: data/nimbus.sqlite3
- FAISS index: data/nimbus.faiss

These files form one logical snapshot: SQLite contains chunk/vector IDs and metadata; FAISS contains matching vectors and the ID map. Preserve both from the same quiescent point.

## Native-host backup

Stop the API before copying the pair (or use SQLite's online backup API while coordinating an atomic FAISS snapshot):

    mkdir -p .local-backups/manual-$(date +%Y%m%d-%H%M%S)
    DEST=$(find .local-backups -maxdepth 1 -type d -name 'manual-*' | sort | tail -1)
    cp data/nimbus.sqlite3 data/nimbus.faiss "$DEST/"
    shasum -a 256 "$DEST/nimbus.sqlite3" "$DEST/nimbus.faiss" > "$DEST/SHA256SUMS"

Keep the directory outside Git. Do not put credentials, .env, OAuth client JSON or access/refresh tokens in the data backup.

## Docker named-volume backup

Use a read-only mount for source data and copy both files in one maintenance window. For SQLite, use sqlite3.Connection.backup() rather than copying a live WAL database. Copy FAISS from the same snapshot. Keep the archive private and verify checksums before restore.

## Restore into an isolated location

1. Stop the target application.
2. Create a new empty data directory or volume. Do not overwrite the only existing database/index.
3. Restore both files into that empty location.
4. Open SQLite read-only and verify PRAGMA quick_check returns ok and PRAGMA foreign_key_check returns no rows.
5. Open FAISS with faiss.read_index; compare index.ntotal to the count of chunk rows, then compare every FAISS ID-map value to SQLite chunks.vector_id.
6. Start the restored instance on a different loopback port with DATA_DIR, SQLITE_PATH and FAISS_INDEX_PATH pointing to the restored files.
7. Run a grounded question, verify its source/page citation, stop the process, restart, and ask again.
8. Consider the backup usable only after the restored application answers from it after restart.

The 30 December 2026 isolated clean-clone restore passed SQLite quick_check, zero foreign-key violations, 44 vectors and exact vector-ID parity. The isolated Docker-volume snapshot passed with 36 vectors and exact parity. The original application data was not used as a restore target.
