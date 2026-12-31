from __future__ import annotations

import json
import secrets
import sqlite3
import uuid
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import numpy as np

from models import Chunk, IndexedChunk


class SQLiteRepository:
    def __init__(self, database_path: Path):
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.database_path, timeout=30)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 30000")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self) -> None:
        with self.connection() as db:
            db.execute("PRAGMA journal_mode = WAL")
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    doc_id TEXT PRIMARY KEY,
                    file_name TEXT NOT NULL,
                    mime_type TEXT NOT NULL,
                    source TEXT NOT NULL DEFAULT 'gdrive',
                    modified_time TEXT,
                    checksum_hint TEXT,
                    content_sha256 TEXT,
                    folder_path TEXT NOT NULL DEFAULT '',
                    web_view_link TEXT,
                    is_archived INTEGER NOT NULL DEFAULT 0,
                    is_restricted INTEGER NOT NULL DEFAULT 0,
                    status TEXT NOT NULL,
                    extraction_method TEXT,
                    page_count INTEGER,
                    last_error TEXT,
                    indexed_at TEXT,
                    metadata_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE INDEX IF NOT EXISTS idx_documents_status ON documents(status);
                CREATE INDEX IF NOT EXISTS idx_documents_folder ON documents(folder_path);
                CREATE INDEX IF NOT EXISTS idx_documents_hash ON documents(content_sha256);

                CREATE TABLE IF NOT EXISTS chunks (
                    chunk_id TEXT PRIMARY KEY,
                    doc_id TEXT NOT NULL REFERENCES documents(doc_id) ON DELETE CASCADE,
                    chunk_index INTEGER NOT NULL,
                    chunk_text TEXT NOT NULL,
                    page_number INTEGER,
                    section_title TEXT,
                    vector_id INTEGER NOT NULL UNIQUE,
                    embedding BLOB NOT NULL,
                    metadata_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(doc_id, chunk_index)
                );
                CREATE INDEX IF NOT EXISTS idx_chunks_doc ON chunks(doc_id);
                CREATE INDEX IF NOT EXISTS idx_chunks_vector ON chunks(vector_id);

                CREATE TABLE IF NOT EXISTS sync_runs (
                    sync_id TEXT PRIMARY KEY,
                    started_at TEXT NOT NULL,
                    finished_at TEXT,
                    status TEXT NOT NULL,
                    report_json TEXT NOT NULL DEFAULT '{}',
                    error TEXT
                );

                CREATE TABLE IF NOT EXISTS sync_events (
                    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    sync_id TEXT,
                    doc_id TEXT,
                    event_type TEXT NOT NULL,
                    detail TEXT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE INDEX IF NOT EXISTS idx_sync_events_sync ON sync_events(sync_id);
                """
            )

    @staticmethod
    def _document_values(document: dict[str, Any]) -> tuple[Any, ...]:
        return (
            document["doc_id"], document["file_name"], document["mime_type"],
            document.get("source", "gdrive"), document.get("modified_time"),
            document.get("checksum_hint"), document.get("content_sha256"),
            document.get("folder_path", ""), document.get("web_view_link"),
            int(bool(document.get("is_archived"))), int(bool(document.get("is_restricted"))),
            document.get("status", "discovered"), document.get("extraction_method"),
            document.get("page_count"), document.get("last_error"), document.get("indexed_at"),
            json.dumps(document.get("metadata", {}), ensure_ascii=False, default=str),
        )

    def upsert_document(self, document: dict[str, Any]) -> None:
        values = self._document_values(document)
        with self.connection() as db:
            db.execute(
                """INSERT INTO documents(
                    doc_id,file_name,mime_type,source,modified_time,checksum_hint,content_sha256,
                    folder_path,web_view_link,is_archived,is_restricted,status,extraction_method,
                    page_count,last_error,indexed_at,metadata_json
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(doc_id) DO UPDATE SET
                    file_name=excluded.file_name, mime_type=excluded.mime_type, source=excluded.source,
                    modified_time=excluded.modified_time, checksum_hint=excluded.checksum_hint,
                    content_sha256=excluded.content_sha256, folder_path=excluded.folder_path,
                    web_view_link=excluded.web_view_link, is_archived=excluded.is_archived,
                    is_restricted=excluded.is_restricted, status=excluded.status,
                    extraction_method=excluded.extraction_method, page_count=excluded.page_count,
                    last_error=excluded.last_error, indexed_at=excluded.indexed_at,
                    metadata_json=excluded.metadata_json, updated_at=CURRENT_TIMESTAMP""",
                values,
            )

    def update_document_metadata(self, doc_id: str, *, file_name: str, folder_path: str,
                                 modified_time: str | None, checksum_hint: str | None,
                                 web_view_link: str | None, is_archived: bool,
                                 is_restricted: bool, metadata: dict[str, Any] | None = None) -> None:
        with self.connection() as db:
            db.execute(
                """UPDATE documents SET file_name=?, folder_path=?, modified_time=?, checksum_hint=?,
                   web_view_link=?, is_archived=?, is_restricted=?, metadata_json=?, updated_at=CURRENT_TIMESTAMP
                   WHERE doc_id=?""",
                (file_name, folder_path, modified_time, checksum_hint, web_view_link,
                 int(is_archived), int(is_restricted),
                 json.dumps(metadata or {}, ensure_ascii=False, default=str), doc_id),
            )

    def get_document(self, doc_id: str) -> dict[str, Any] | None:
        with self.connection() as db:
            row = db.execute("SELECT * FROM documents WHERE doc_id=?", (doc_id,)).fetchone()
        return self._row_to_document(row) if row else None

    def list_documents(self) -> list[dict[str, Any]]:
        with self.connection() as db:
            rows = db.execute("SELECT * FROM documents ORDER BY folder_path,file_name").fetchall()
        return [self._row_to_document(row) for row in rows]

    @staticmethod
    def _row_to_document(row: sqlite3.Row) -> dict[str, Any]:
        result = dict(row)
        result["is_archived"] = bool(result["is_archived"])
        result["is_restricted"] = bool(result["is_restricted"])
        result["metadata"] = json.loads(result.pop("metadata_json") or "{}")
        return result

    def replace_chunks(self, doc_id: str, chunks: list[Chunk], embeddings: np.ndarray) -> tuple[list[int], list[tuple[int, np.ndarray]]]:
        if len(chunks) != embeddings.shape[0]:
            raise ValueError("Chunk count must match embedding count")
        old_ids: list[int] = []
        new_vectors: list[tuple[int, np.ndarray]] = []
        with self.connection() as db:
            old_ids = [int(r[0]) for r in db.execute("SELECT vector_id FROM chunks WHERE doc_id=?", (doc_id,)).fetchall()]
            db.execute("DELETE FROM chunks WHERE doc_id=?", (doc_id,))
            document_row = db.execute(
                "SELECT file_name,mime_type,source,modified_time,folder_path FROM documents WHERE doc_id=?",
                (doc_id,),
            ).fetchone()
            if document_row is None:
                raise ValueError(f"Cannot insert chunks for unknown document ID: {doc_id}")
            for chunk, vector in zip(chunks, embeddings):
                chunk_id = uuid.uuid4().hex
                vector_id = secrets.randbits(60) + 1
                embedding = np.asarray(vector, dtype=np.float32)
                metadata = dict(chunk.metadata)
                metadata.update({
                    "drive_file_id": doc_id,
                    "file_name": document_row["file_name"],
                    "mime_type": document_row["mime_type"],
                    "source": document_row["source"],
                    "modified_time": document_row["modified_time"],
                    "folder_path": document_row["folder_path"],
                    "chunk_index": chunk.chunk_index,
                    "page_number": chunk.page_number,
                    "section_title": chunk.section_title,
                })
                db.execute(
                    """INSERT INTO chunks(chunk_id,doc_id,chunk_index,chunk_text,page_number,
                       section_title,vector_id,embedding,metadata_json)
                       VALUES(?,?,?,?,?,?,?,?,?)""",
                    (chunk_id, doc_id, chunk.chunk_index, chunk.text, chunk.page_number,
                     chunk.section_title, vector_id, embedding.tobytes(),
                     json.dumps(metadata, ensure_ascii=False, default=str)),
                )
                new_vectors.append((vector_id, embedding))
        return old_ids, new_vectors

    def remove_document(self, doc_id: str) -> list[int]:
        with self.connection() as db:
            vector_ids = [int(r[0]) for r in db.execute("SELECT vector_id FROM chunks WHERE doc_id=?", (doc_id,)).fetchall()]
            db.execute("DELETE FROM documents WHERE doc_id=?", (doc_id,))
        return vector_ids

    def clear_document_chunks(self, doc_id: str) -> list[int]:
        with self.connection() as db:
            ids = [int(r[0]) for r in db.execute("SELECT vector_id FROM chunks WHERE doc_id=?", (doc_id,)).fetchall()]
            db.execute("DELETE FROM chunks WHERE doc_id=?", (doc_id,))
        return ids

    def get_chunks_by_vector_ids(self, vector_ids: Iterable[int], *, include_archived: bool = False,
                                 include_restricted: bool = False) -> list[IndexedChunk]:
        ids = list(dict.fromkeys(int(value) for value in vector_ids))
        if not ids:
            return []
        placeholders = ",".join("?" for _ in ids)
        conditions = ["c.vector_id IN (" + placeholders + ")", "d.status='indexed'"]
        if not include_archived:
            conditions.append("d.is_archived=0")
        if not include_restricted:
            conditions.append("d.is_restricted=0")
        sql = f"""SELECT c.chunk_id,c.doc_id,c.chunk_index,c.chunk_text,c.page_number,c.section_title,
                         c.vector_id,d.file_name,d.folder_path,d.source,d.is_archived,d.is_restricted,d.web_view_link
                  FROM chunks c JOIN documents d ON d.doc_id=c.doc_id
                  WHERE {' AND '.join(conditions)}"""  # nosec B608 - conditions are constant clauses; vector IDs are bound as parameters.
        with self.connection() as db:
            rows = db.execute(sql, ids).fetchall()
        by_id = {int(row["vector_id"]): row for row in rows}
        return [self._row_to_indexed_chunk(by_id[vector_id]) for vector_id in ids if vector_id in by_id]

    @staticmethod
    def _row_to_indexed_chunk(row: sqlite3.Row) -> IndexedChunk:
        return IndexedChunk(
            chunk_id=row["chunk_id"], doc_id=row["doc_id"], vector_id=int(row["vector_id"]),
            chunk_index=int(row["chunk_index"]), text=row["chunk_text"], file_name=row["file_name"],
            folder_path=row["folder_path"], source=row["source"], page_number=row["page_number"],
            section_title=row["section_title"], is_archived=bool(row["is_archived"]),
            is_restricted=bool(row["is_restricted"]), web_view_link=row["web_view_link"],
        )

    def get_all_embeddings(self, dimension: int = 384) -> tuple[list[int], np.ndarray]:
        with self.connection() as db:
            rows = db.execute(
                """SELECT c.vector_id,c.embedding FROM chunks c
                   JOIN documents d ON d.doc_id=c.doc_id WHERE d.status='indexed'
                   ORDER BY c.rowid"""
            ).fetchall()
        if not rows:
            return [], np.empty((0, dimension), dtype=np.float32)
        vectors = [np.frombuffer(row["embedding"], dtype=np.float32).copy() for row in rows]
        return [int(row["vector_id"]) for row in rows], np.vstack(vectors)

    def begin_sync(self, sync_id: str, started_at: str) -> None:
        with self.connection() as db:
            db.execute("INSERT INTO sync_runs(sync_id,started_at,status) VALUES(?,?,?)", (sync_id, started_at, "running"))

    def finish_sync(self, sync_id: str, finished_at: str, status: str, report: dict[str, Any], error: str | None = None) -> None:
        with self.connection() as db:
            db.execute(
                "UPDATE sync_runs SET finished_at=?,status=?,report_json=?,error=? WHERE sync_id=?",
                (finished_at, status, json.dumps(report, ensure_ascii=False, default=str), error, sync_id),
            )

    def record_event(self, sync_id: str | None, doc_id: str | None, event_type: str, detail: str | None = None) -> None:
        with self.connection() as db:
            db.execute(
                "INSERT INTO sync_events(sync_id,doc_id,event_type,detail) VALUES(?,?,?,?)",
                (sync_id, doc_id, event_type, detail),
            )

    def counts(self) -> dict[str, int]:
        with self.connection() as db:
            docs = db.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
            indexed = db.execute("SELECT COUNT(*) FROM documents WHERE status='indexed'").fetchone()[0]
            chunks = db.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
        return {"documents": int(docs), "indexed_documents": int(indexed), "chunks": int(chunks)}

    def list_sync_runs(self, limit: int = 10) -> list[dict[str, Any]]:
        if not 1 <= limit <= 100:
            raise ValueError("Sync history limit must be between 1 and 100.")
        with self.connection() as db:
            rows = db.execute(
                """SELECT sync_id,started_at,finished_at,status,report_json
                   FROM sync_runs ORDER BY started_at DESC LIMIT ?""",
                (limit,),
            ).fetchall()
        results: list[dict[str, Any]] = []
        for row in rows:
            report = json.loads(row["report_json"] or "{}")
            results.append({
                "sync_id": row["sync_id"],
                "started_at": row["started_at"],
                "finished_at": row["finished_at"],
                "status": row["status"],
                "source": report.get("source"),
                "files_discovered": int(report.get("files_discovered", 0)),
                "files_added": int(report.get("files_added", 0)),
                "files_updated": int(report.get("files_updated", 0)),
                "files_renamed": int(report.get("files_renamed", 0)),
                "files_deleted": int(report.get("files_deleted", 0)),
                "files_skipped": int(report.get("files_skipped", 0)),
                "processing_failures": int(report.get("processing_failures", 0)),
                "chunks_created": int(report.get("chunks_created", 0)),
            })
        return results
