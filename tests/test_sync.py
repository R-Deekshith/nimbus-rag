from __future__ import annotations

import hashlib
import zipfile
from pathlib import Path

import fitz

from connectors.local_dataset import LocalDatasetConnector
from database.repository import SQLiteRepository
from models import DriveFile
from processing.chunker import TextChunker
from processing.document_processor import DocumentProcessor
from search.vector_store import PersistentVectorStore
from services.sync_service import DriveSyncService
from tests.helpers import FakeEmbedder


class MutableConnector:
    source_name = "gdrive"
    def __init__(self):
        self.files = {}
        self.bytes = {}

    def put(self, file_id, name, content, *, folder="Policies", modified="1", mime="text/plain"):
        self.bytes[file_id] = content
        self.files[file_id] = DriveFile(
            file_id=file_id, name=name, mime_type=mime, modified_time=modified,
            checksum_hint=hashlib.md5(content).hexdigest(), folder_path=folder,
        )

    def list_files(self, root_folder_id=None):
        return list(self.files.values())

    def download_file(self, file):
        return self.bytes[file.file_id]


def make_service(settings, connector):
    repository = SQLiteRepository(settings.sqlite_path)
    store = PersistentVectorStore(settings.faiss_index_path, settings.embedding_dimension)
    service = DriveSyncService(
        settings, connector, repository, DocumentProcessor(ocr_enabled=False),
        TextChunker(settings.chunk_size, settings.chunk_overlap), FakeEmbedder(), store,
    )
    return service, repository, store


def test_sync_add_unchanged_update_rename_delete(settings):
    connector = MutableConnector()
    connector.put("file-1", "Refund_Policy.txt", b"Refunds accepted within 14 days. Original packaging required.")
    service, repository, store = make_service(settings, connector)

    first = service.sync()
    assert first["files_added"] == 1 and store.ntotal > 0
    first_doc = repository.get_document("file-1")
    assert first_doc["status"] == "indexed"

    second = service.sync()
    assert second["files_added"] == 0 and second["files_updated"] == 0

    connector.put("file-1", "Refunds_Current.txt", b"Refunds accepted within 14 days. Original packaging required.", modified="2")
    renamed = service.sync()
    assert renamed["files_renamed"] == 1
    assert repository.get_document("file-1")["file_name"] == "Refunds_Current.txt"

    connector.put("file-1", "Refunds_Current.txt", b"Refunds accepted within 10 days. Original packaging required.", modified="3")
    updated = service.sync()
    assert updated["files_updated"] == 1
    assert repository.get_document("file-1")["content_sha256"] == hashlib.sha256(connector.bytes["file-1"]).hexdigest()

    connector.files.clear()
    deleted = service.sync()
    assert deleted["files_deleted"] == 1
    assert repository.get_document("file-1") is None
    assert store.ntotal == 0


def test_one_bad_file_does_not_stop_other_documents(settings):
    connector = MutableConnector()
    connector.put("bad", "corrupt.pdf", b"not-pdf", mime="application/pdf")
    connector.put("good", "good.txt", b"This document says supplier delivery is Tuesday.")
    service, repository, store = make_service(settings, connector)
    report = service.sync()
    assert report["processing_failures"] == 1
    assert report["files_added"] == 1
    assert repository.get_document("bad")["status"] == "error"
    assert repository.get_document("good")["status"] == "indexed"
    assert store.ntotal > 0


def test_archive_and_restricted_folder_are_not_indexed(settings):
    connector = MutableConnector()
    connector.put("archive", "old.txt", b"This is an obsolete old refund policy.", folder="Archive")
    connector.put("restricted", "leadership.txt", b"Private salary information.", folder="Restricted")
    service, repository, store = make_service(settings, connector)
    report = service.sync()
    assert report["files_skipped"] == 2
    assert repository.get_document("archive")["status"] == "archived"
    assert repository.get_document("restricted")["status"] == "restricted_excluded"
    assert store.ntotal == 0


def test_exact_duplicate_content_is_not_indexed_twice(settings):
    connector = MutableConnector()
    content = b"Kaveri Logistics payment terms are 45 days from invoice date."
    connector.put("first", "vendor_a.txt", content)
    connector.put("second", "vendor_b.txt", content)
    service, repository, store = make_service(settings, connector)
    report = service.sync()
    assert report["files_added"] == 1
    assert report["files_skipped"] == 1
    assert repository.get_document("second")["status"] == "duplicate"
    assert store.ntotal == 1


def test_full_nimbus_dataset_ingestion_records_expected_edge_cases(settings):
    root = Path(__file__).resolve().parents[1]
    archive_path = root / "sample_data" / "nimbus_sample_data.zip"
    extracted = settings.data_dir / "nimbus-sample-extracted"
    extracted.mkdir(parents=True)
    with zipfile.ZipFile(archive_path) as archive:
        archive.extractall(extracted)
    dataset_root = extracted / "nimbus_sample_data" / "drive_upload"
    if not dataset_root.exists():
        # The upstream archive may omit the top-level directory wrapper.
        dataset_root = extracted / "drive_upload"
    connector = LocalDatasetConnector(dataset_root)
    repository = SQLiteRepository(settings.sqlite_path)
    store = PersistentVectorStore(settings.faiss_index_path, settings.embedding_dimension)
    service = DriveSyncService(
        settings, connector, repository, DocumentProcessor(ocr_enabled=True, ocr_dpi=300),
        TextChunker(settings.chunk_size, settings.chunk_overlap), FakeEmbedder(settings.embedding_dimension), store,
    )
    report = service.sync()
    assert report["files_discovered"] >= 14
    assert report["processing_failures"] >= 2  # corrupt and password-protected PDFs at minimum
    assert report["files_added"] >= 7
    assert store.ntotal > 0
    docs = {doc["file_name"]: doc for doc in repository.list_documents()}
    assert docs["Leadership_Compensation.txt"]["status"] == "restricted_excluded"
    assert docs["Refund_Policy_2024.pdf"]["status"] == "archived"
    assert docs["Board_Minutes_Locked.pdf"]["status"] == "error"
    assert docs["Corrupt_Report.pdf"]["status"] == "error"
    assert docs["Empty_Notes.txt"]["status"] == "error"
    assert docs["Vendor_Agreement_Scanned.pdf"]["status"] == "indexed"
    assert "OCR" in (docs["Vendor_Agreement_Scanned.pdf"]["extraction_method"] or "").upper() or "tesseract" in (docs["Vendor_Agreement_Scanned.pdf"]["extraction_method"] or "").lower()
    indexed_chunks = repository.get_chunks_by_vector_ids(
        [vector_id for vector_id, _ in store.search(FakeEmbedder().embed_query("Kaveri Logistics vendor payment terms"), 20)]
    )
    assert all(not item.is_restricted and not item.is_archived for item in indexed_chunks)


def test_nimbus_readme_second_sync_edit_rename_delete(settings):
    """Mock the three documented Google Drive changes while retaining stable file IDs."""
    connector = MutableConnector()
    refund_v2 = (
        b"REFUND POLICY Version 2.0 Effective April 1, 2026. Returns are accepted within 14 days of delivery. "
        b"Items must be unused and in original packaging. No restocking fee."
    )
    refund_v3 = (
        b"REFUND POLICY Version 3.0 Effective December 1, 2026. Returns are accepted within 10 days of delivery. "
        b"Items must be unused and in original packaging. No restocking fee."
    )
    old_sop = b"SOP-SEC-014 Version 3.1. Report a lost laptop to the IT helpdesk within two hours."
    leave_docx = __import__("io").BytesIO()
    from docx import Document
    document = Document()
    document.add_paragraph("LEAVE POLICY Interns receive 6 earned leaves and 4 casual leaves.")
    document.save(leave_docx)

    def make_pdf(text: bytes) -> bytes:
        import fitz
        doc = fitz.open()
        page = doc.new_page()
        page.insert_textbox(fitz.Rect(60, 60, 540, 740), text.decode("utf-8"), fontsize=12)
        result = doc.tobytes()
        doc.close()
        return result

    connector.put("drive-refund-id", "Refund_Policy.pdf", make_pdf(refund_v2), modified="2026-04-01", mime="application/pdf")
    connector.put("drive-sop-id", "IT_Security_SOP.txt", old_sop, folder="SOPs", modified="2026-04-01")
    connector.put("drive-leave-id", "Leave_Policy.docx", leave_docx.getvalue(), folder="HR", modified="2026-04-01",
                  mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    service, repository, store = make_service(settings, connector)

    initial = service.sync()
    assert initial["files_added"] == 3
    assert "14 days" in " ".join(" ".join(c.text.split()) for c in repository.get_chunks_by_vector_ids(
        [vid for vid, _ in store.search(FakeEmbedder(settings.embedding_dimension).embed_query("refund return days"), 20)]
    ))

    # Drive Manage versions: same PDF file ID, different content and modified timestamp.
    connector.put("drive-refund-id", "Refund_Policy.pdf", make_pdf(refund_v3), modified="2026-12-01", mime="application/pdf")
    # Drive rename: same ID and identical bytes.
    connector.put("drive-sop-id", "SOP-SEC-014.txt", old_sop, folder="SOPs", modified="2026-12-02")
    # Drive trash: file no longer appears in the complete folder listing.
    connector.files.pop("drive-leave-id")
    connector.bytes.pop("drive-leave-id")

    second = service.sync()
    assert second["files_updated"] == 1
    assert second["files_renamed"] == 1
    assert second["files_deleted"] == 1
    assert repository.get_document("drive-leave-id") is None
    assert repository.get_document("drive-sop-id")["file_name"] == "SOP-SEC-014.txt"
    refund_chunks = repository.get_chunks_by_vector_ids(
        [vid for vid, _ in store.search(FakeEmbedder(settings.embedding_dimension).embed_query("refund return days"), 20)]
    )
    refund_text = " ".join(" ".join(chunk.text.split()) for chunk in refund_chunks)
    assert "Version 3.0" in refund_text and "10 days" in refund_text
    assert "Version 2.0" not in refund_text
    assert store.ntotal == 2  # the refund policy and renamed SOP remain indexed


def test_duplicate_is_promoted_when_primary_is_deleted(settings):
    connector = MutableConnector()
    content = b"A policy about vendor payment terms of 45 days."
    connector.put("primary", "primary.txt", content)
    connector.put("copy", "copy.txt", content)
    service, repository, store = make_service(settings, connector)
    first = service.sync()
    assert first["files_added"] == 1 and first["files_skipped"] == 1
    assert repository.get_document("copy")["status"] == "duplicate"
    connector.files.pop("primary")
    connector.bytes.pop("primary")
    second = service.sync()
    assert second["files_deleted"] == 1
    assert second["files_promoted"] == 1
    assert repository.get_document("copy")["status"] == "indexed"
    assert store.ntotal == 1


def test_failed_modified_document_does_not_keep_stale_chunks(settings):
    connector = MutableConnector()
    connector.put("changing", "current.txt", b"The current policy allows a 14 day refund window.")
    service, repository, store = make_service(settings, connector)
    first = service.sync()
    assert first["files_added"] == 1 and store.ntotal > 0

    connector.put("changing", "current.pdf", b"corrupt replacement PDF", modified="2", mime="application/pdf")
    second = service.sync()
    assert second["processing_failures"] == 1
    assert repository.get_document("changing")["status"] == "error"
    assert repository.counts()["chunks"] == 0
    assert store.ntotal == 0


def test_incomplete_drive_listing_does_not_purge_index(settings):
    connector = MutableConnector()
    connector.put("safe", "safe.txt", b"Persistent policy content stays available.")
    service, repository, store = make_service(settings, connector)
    service.sync()
    assert store.ntotal == 1

    def denied_listing(root_folder_id=None):
        raise PermissionError("Drive folder listing returned 403")
    connector.list_files = denied_listing
    import pytest
    with pytest.raises(PermissionError):
        service.sync()
    assert repository.get_document("safe") is not None
    assert store.ntotal == 1
