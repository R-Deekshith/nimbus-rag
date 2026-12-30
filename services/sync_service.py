from __future__ import annotations

import hashlib
import logging
import uuid
from datetime import UTC, datetime
from pathlib import PurePosixPath
from threading import Lock
from typing import Any

import numpy as np

from config.settings import Settings
from database.repository import SQLiteRepository
from embedding.embedder import Embedder
from models import DriveFile, UnsupportedDocumentError
from processing.chunker import TextChunker
from processing.document_processor import DocumentProcessor
from search.vector_store import PersistentVectorStore

logger = logging.getLogger(__name__)


class DriveSyncService:
    """Incrementally synchronize a complete configured folder tree into SQLite + vector search."""

    def __init__(self, settings: Settings, connector: Any, repository: SQLiteRepository,
                 processor: DocumentProcessor, chunker: TextChunker, embedder: Embedder,
                 vector_store: PersistentVectorStore, on_index_changed=None):
        self.settings = settings
        self.connector = connector
        self.repository = repository
        self.processor = processor
        self.chunker = chunker
        self.embedder = embedder
        self.vector_store = vector_store
        self.on_index_changed = on_index_changed
        self._sync_lock = Lock()

    @staticmethod
    def _now() -> str:
        return datetime.now(UTC).isoformat()

    @staticmethod
    def _checksum(data: bytes) -> str:
        return hashlib.sha256(data).hexdigest()

    def _path_flags(self, folder_path: str) -> tuple[bool, bool]:
        parts = {part.casefold() for part in PurePosixPath(folder_path).parts}
        return (
            any(name.casefold() in parts for name in self.settings.archive_folder_names),
            any(name.casefold() in parts for name in self.settings.restricted_folder_names),
        )

    def _source_metadata(self, file: DriveFile, extra: dict[str, Any] | None = None) -> dict[str, Any]:
        metadata = {
            "drive_file_id": file.file_id,
            "file_name": file.name,
            "mime_type": file.mime_type,
            "source": getattr(self.connector, "source_name", "gdrive"),
            "modified_time": file.modified_time,
            "checksum_hint": file.checksum_hint,
            "folder_path": file.folder_path,
            "web_view_link": file.web_view_link,
            **file.raw_metadata,
        }
        if extra:
            metadata.update(extra)
        return metadata

    def _document_record(self, file: DriveFile, *, status: str, content_sha256: str | None = None,
                         method: str | None = None, page_count: int | None = None,
                         error: str | None = None, metadata: dict[str, Any] | None = None) -> dict[str, Any]:
        is_archived, is_restricted = self._path_flags(file.folder_path)
        return {
            "doc_id": file.file_id,
            "file_name": file.name,
            "mime_type": file.mime_type,
            "source": getattr(self.connector, "source_name", "gdrive"),
            "modified_time": file.modified_time,
            "checksum_hint": file.checksum_hint,
            "content_sha256": content_sha256,
            "folder_path": file.folder_path,
            "web_view_link": file.web_view_link,
            "is_archived": is_archived,
            "is_restricted": is_restricted,
            "status": status,
            "extraction_method": method,
            "page_count": page_count,
            "last_error": error,
            "indexed_at": self._now() if status == "indexed" else None,
            "metadata": self._source_metadata(file, metadata),
        }

    def _store_extraction(self, file: DriveFile, content: bytes, content_hash: str) -> tuple[int, str, int | None]:
        extraction = self.processor.extract(content, file.mime_type, file.name)
        if not extraction.text.strip():
            raise ValueError("No text extracted; document is empty or image-only and OCR produced no text.")
        chunks = self.chunker.split(extraction)
        if not chunks:
            raise ValueError("Document produced no non-empty chunks.")
        vectors = self.embedder.embed_documents([chunk.text for chunk in chunks])
        if vectors.shape[0] != len(chunks):
            raise RuntimeError("Embedding provider returned a different number of vectors than chunks.")
        if vectors.ndim != 2 or vectors.shape[1] != self.settings.embedding_dimension:
            raise RuntimeError(
                f"Embedding dimension mismatch: expected {self.settings.embedding_dimension}, got {vectors.shape}. "
                "Set EMBEDDING_DIMENSION to the model's actual dimension."
            )
        old_ids, new_vectors = self.repository.replace_chunks(file.file_id, chunks, vectors)
        self.vector_store.remove(old_ids)
        if new_vectors:
            self.vector_store.add(
                np.vstack([vector for _, vector in new_vectors]),
                [vector_id for vector_id, _ in new_vectors],
            )
        return len(chunks), extraction.method, extraction.page_count, extraction.warnings

    def sync(self) -> dict[str, Any]:
        if not self._sync_lock.acquire(blocking=False):
            raise RuntimeError("A synchronization is already running; retry after it completes.")
        try:
            return self._sync_locked()
        finally:
            self._sync_lock.release()

    def _sync_locked(self) -> dict[str, Any]:
        sync_id = uuid.uuid4().hex
        started = self._now()
        self.repository.begin_sync(sync_id, started)
        report: dict[str, Any] = {
            "sync_id": sync_id,
            "source": getattr(self.connector, "source_name", "gdrive"),
            "files_discovered": 0,
            "files_added": 0,
            "files_updated": 0,
            "files_renamed": 0,
            "files_deleted": 0,
            "files_promoted": 0,
            "files_skipped": 0,
            "processing_failures": 0,
            "chunks_created": 0,
            "details": [],
        }
        seen_ids: set[str] = set()
        try:
            actual_dimension = int(self.embedder.dimension)
            if actual_dimension != self.settings.embedding_dimension:
                raise RuntimeError(
                    f"Embedding model dimension is {actual_dimension}, but EMBEDDING_DIMENSION is "
                    f"{self.settings.embedding_dimension}. Correct the setting before syncing."
                )
            files = self.connector.list_files(self.settings.drive_root_folder_id)
            report["files_discovered"] = len(files)
            existing_docs = {
                doc["doc_id"]: doc for doc in self.repository.list_documents()
                if doc.get("source") == report["source"]
            }
            active_hashes: dict[str, str] = {}
            for doc in existing_docs.values():
                if doc.get("content_sha256") and doc.get("status") == "indexed" and not doc.get("is_archived"):
                    active_hashes.setdefault(doc["content_sha256"], doc["doc_id"])

            for file in files:
                seen_ids.add(file.file_id)
                previous = existing_docs.get(file.file_id)
                is_archived, is_restricted = self._path_flags(file.folder_path)
                restricted_can_be_indexed = self.settings.index_restricted and bool(self.settings.restricted_access_api_key)
                renamed = bool(previous and (previous["file_name"] != file.name or previous["folder_path"] != file.folder_path))

                if is_archived:
                    old_ids = self.repository.clear_document_chunks(file.file_id)
                    self.vector_store.remove(old_ids)
                    self.repository.upsert_document(self._document_record(file, status="archived", metadata={"reason": "Archive folder excluded from active retrieval"}))
                    report["files_skipped"] += 1
                    report["details"].append({"file": file.name, "action": "excluded_archive"})
                    continue

                if is_restricted and not restricted_can_be_indexed:
                    old_ids = self.repository.clear_document_chunks(file.file_id)
                    self.vector_store.remove(old_ids)
                    self.repository.upsert_document(self._document_record(file, status="restricted_excluded", metadata={"reason": "Restricted indexing and a separate access key must both be configured"}))
                    report["files_skipped"] += 1
                    report["details"].append({"file": file.name, "action": "excluded_restricted"})
                    continue

                if previous and previous.get("status") == "duplicate":
                    primary_id = previous.get("metadata", {}).get("duplicate_of")
                    primary = self.repository.get_document(primary_id) if primary_id else None
                    duplicate_unchanged = (
                        previous.get("modified_time") == file.modified_time
                        and previous.get("checksum_hint") == file.checksum_hint
                        and primary and primary.get("status") == "indexed"
                    )
                    if duplicate_unchanged:
                        report["details"].append({"file": file.name, "action": "unchanged_duplicate"})
                        continue

                metadata_unchanged = bool(
                    previous
                    and previous.get("modified_time") == file.modified_time
                    and previous.get("checksum_hint") == file.checksum_hint
                    and previous.get("status") == "indexed"
                    and not renamed
                )
                if metadata_unchanged:
                    report["details"].append({"file": file.name, "action": "unchanged"})
                    continue

                try:
                    data = self.connector.download_file(file)
                    digest = self._checksum(data)
                    old_digest = previous.get("content_sha256") if previous else None
                    if old_digest and old_digest != digest and active_hashes.get(old_digest) == file.file_id:
                        active_hashes.pop(old_digest, None)
                    if previous and previous.get("content_sha256") == digest and previous.get("status") == "indexed":
                        self.repository.update_document_metadata(
                            file.file_id, file_name=file.name, folder_path=file.folder_path,
                            modified_time=file.modified_time, checksum_hint=file.checksum_hint,
                            web_view_link=file.web_view_link, is_archived=False, is_restricted=is_restricted,
                            metadata=self._source_metadata(file),
                        )
                        if renamed:
                            report["files_renamed"] += 1
                            report["details"].append({"file": file.name, "action": "renamed_metadata_only"})
                        else:
                            report["details"].append({"file": file.name, "action": "metadata_updated_content_unchanged"})
                        continue

                    duplicate_of = active_hashes.get(digest)
                    if duplicate_of and duplicate_of != file.file_id and not is_restricted:
                        old_ids = self.repository.clear_document_chunks(file.file_id)
                        self.vector_store.remove(old_ids)
                        self.repository.upsert_document(self._document_record(
                            file, status="duplicate", content_sha256=digest,
                            metadata=self._source_metadata(file, {"duplicate_of": duplicate_of, "reason": "Identical content already indexed"}),
                        ))
                        report["files_skipped"] += 1
                        report["details"].append({"file": file.name, "action": "duplicate", "duplicate_of": duplicate_of})
                        continue

                    # Insert document metadata first because chunks have a foreign-key relationship.
                    pre_record = self._document_record(file, status="processing", content_sha256=digest)
                    self.repository.upsert_document(pre_record)
                    chunk_count, method, page_count, extraction_warnings = self._store_extraction(file, data, digest)
                    record = self._document_record(
                        file, status="indexed", content_sha256=digest, method=method, page_count=page_count,
                        metadata=self._source_metadata(file, {"extraction_warnings": extraction_warnings}),
                    )
                    self.repository.upsert_document(record)
                    active_hashes[digest] = file.file_id
                    report["chunks_created"] += chunk_count
                    if previous:
                        report["files_updated"] += 1
                        report["details"].append({"file": file.name, "action": "updated", "chunks": chunk_count, "method": method})
                    else:
                        report["files_added"] += 1
                        report["details"].append({"file": file.name, "action": "added", "chunks": chunk_count, "method": method})
                    if renamed:
                        report["files_renamed"] += 1
                except UnsupportedDocumentError as exc:
                    old_ids = self.repository.clear_document_chunks(file.file_id)
                    self.vector_store.remove(old_ids)
                    self.repository.upsert_document(self._document_record(
                        file, status="skipped_unsupported", error=str(exc), metadata=file.raw_metadata,
                    ))
                    report["files_skipped"] += 1
                    report["details"].append({"file": file.name, "action": "skipped_unsupported", "reason": str(exc)})
                    self.repository.record_event(sync_id, file.file_id, "unsupported_document", str(exc))
                except Exception as exc:
                    logger.exception("Failed to process document %s (%s)", file.name, file.file_id)
                    old_ids = self.repository.clear_document_chunks(file.file_id)
                    self.vector_store.remove(old_ids)
                    self.repository.upsert_document(self._document_record(
                        file, status="error", error=f"{type(exc).__name__}: {exc}",
                        metadata=self._source_metadata(file),
                    ))
                    report["processing_failures"] += 1
                    report["details"].append({"file": file.name, "action": "failed", "error": f"{type(exc).__name__}: {exc}"})
                    self.repository.record_event(sync_id, file.file_id, "processing_error", str(exc))

            # Missing items in a complete folder listing are deleted/trashed/moved outside the root.
            for doc_id, previous in existing_docs.items():
                if doc_id not in seen_ids:
                    vector_ids = self.repository.remove_document(doc_id)
                    self.vector_store.remove(vector_ids)
                    report["files_deleted"] += 1
                    report["details"].append({"file": previous.get("file_name"), "action": "deleted_or_moved_out"})

            # If a duplicate's primary file was removed or became unindexable, promote the
            # still-present copy so knowledge is not lost merely because the preferred copy vanished.
            current_docs = {doc["doc_id"]: doc for doc in self.repository.list_documents()
                            if doc.get("source") == report["source"]}
            files_by_id = {item.file_id: item for item in files}
            for doc_id, duplicate_doc in current_docs.items():
                if duplicate_doc.get("status") != "duplicate" or doc_id not in files_by_id:
                    continue
                primary_id = duplicate_doc.get("metadata", {}).get("duplicate_of")
                primary = current_docs.get(primary_id) if primary_id else None
                if primary and primary.get("status") == "indexed":
                    continue
                file = files_by_id[doc_id]
                try:
                    data = self.connector.download_file(file)
                    digest = self._checksum(data)
                    self.repository.upsert_document(self._document_record(file, status="processing", content_sha256=digest))
                    chunk_count, method, page_count, extraction_warnings = self._store_extraction(file, data, digest)
                    self.repository.upsert_document(self._document_record(
                        file, status="indexed", content_sha256=digest, method=method, page_count=page_count,
                        metadata=self._source_metadata(file, {"extraction_warnings": extraction_warnings, "promoted_from_duplicate": True}),
                    ))
                    report["files_promoted"] += 1
                    report["chunks_created"] += chunk_count
                    report["details"].append({"file": file.name, "action": "promoted_duplicate", "chunks": chunk_count})
                except Exception as exc:  # noqa: BLE001 - isolate per-file promotion errors and continue the sync.
                    old_ids = self.repository.clear_document_chunks(doc_id)
                    self.vector_store.remove(old_ids)
                    self.repository.upsert_document(self._document_record(
                        file, status="error", error=f"Duplicate promotion failed: {type(exc).__name__}: {exc}",
                    ))
                    report["processing_failures"] += 1
                    report["details"].append({"file": file.name, "action": "duplicate_promotion_failed", "error": str(exc)})

            ids, matrix = self.repository.get_all_embeddings(self.settings.embedding_dimension)
            self.vector_store.rebuild(matrix, ids)
            if self.on_index_changed:
                self.on_index_changed()
            status = "completed_with_errors" if report["processing_failures"] else "completed"
            self.repository.finish_sync(sync_id, self._now(), status, report)
            return report
        except Exception as exc:
            logger.exception("Synchronization failed before completion")
            self.repository.finish_sync(sync_id, self._now(), "failed", report, f"{type(exc).__name__}: {exc}")
            raise
