from __future__ import annotations

import zipfile
from pathlib import Path

import fitz
import pytest
from docx import Document

from models import (
    DocumentProcessingError,
    ExtractedPage,
    ExtractionResult,
    PasswordProtectedPDFError,
)
from processing.chunker import TextChunker
from processing.document_processor import DocumentProcessor
from processing.text_processor import TextProcessor

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "sample_data" / "nimbus_sample_data.zip"


def test_text_normalization_and_latin1_decoding():
    text, encoding = TextProcessor.decode("Café crème".encode("latin-1"))
    assert encoding in {"cp1252", "latin-1"}
    assert "Café crème" in TextProcessor.normalize(text)
    assert TextProcessor.normalize("a\x00\ufeff b\u200b\r\n  c") == "a b\nc"


def test_chunker_preserves_page_and_heading_and_overlap():
    extraction = ExtractionResult(pages=[
        ExtractedPage(1, "REFUND POLICY\n\n" + "alpha beta gamma " * 40),
        ExtractedPage(2, "COMPLIANCE\n\nsecond page evidence"),
    ], method="test", page_count=2)
    chunks = TextChunker(chunk_size=160, overlap=30).split(extraction)
    assert len(chunks) > 2
    assert chunks[0].page_number == 1
    assert any(item.page_number == 2 for item in chunks)
    assert any(item.section_title == "COMPLIANCE" for item in chunks)
    assert all(len(item.text) <= 160 for item in chunks)


def test_pdf_text_extraction_and_page_numbers():
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Nimbus refund policy: 14 days")
    content = doc.tobytes()
    doc.close()
    extracted = DocumentProcessor(ocr_enabled=False).extract(content, "application/pdf", "refund.pdf")
    assert "14 days" in extracted.text
    assert extracted.pages[0].page_number == 1


def test_password_protected_pdf_is_reported():
    doc = fitz.open()
    doc.new_page().insert_text((72, 72), "secret")
    content = doc.tobytes(encryption=fitz.PDF_ENCRYPT_AES_256, owner_pw="owner", user_pw="reader")
    doc.close()
    with pytest.raises(PasswordProtectedPDFError):
        DocumentProcessor(ocr_enabled=False).extract(content, "application/pdf", "locked.pdf")


def test_corrupt_pdf_is_reported():
    with pytest.raises(DocumentProcessingError):
        DocumentProcessor(ocr_enabled=False).extract(b"not a PDF", "application/pdf", "corrupt.pdf")


def test_docx_paragraphs_and_tables_are_extracted():
    document = Document()
    document.add_paragraph("Nimbus leave policy")
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Intern"
    table.cell(0, 1).text = "6 earned leaves"
    content = __import__("io").BytesIO()
    document.save(content)
    result = DocumentProcessor().extract(content.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "leave.docx")
    assert "Intern" in result.text and "6 earned leaves" in result.text


def test_nimbus_sample_archive_integrity_and_readme():
    with zipfile.ZipFile(ARCHIVE) as archive:
        assert archive.testzip() is None
        names = archive.namelist()
        assert any(name.endswith(("README.txt", "README.md")) for name in names)
        assert any("sync_changes/INSTRUCTIONS.txt" in name for name in names)
        assert any("Edge_Cases/Vendor_Agreement_Scanned.pdf" in name for name in names)


def test_scanned_pdf_ocr_extracts_vendor_terms(tmp_path: Path):
    with zipfile.ZipFile(ARCHIVE) as archive:
        name = next(n for n in archive.namelist() if n.endswith("Vendor_Agreement_Scanned.pdf"))
        content = archive.read(name)
    result = DocumentProcessor(ocr_enabled=True, ocr_dpi=220).extract(content, "application/pdf", "Vendor_Agreement_Scanned.pdf")
    assert "Kaveri Logistics" in result.text
    assert "45 days" in result.text
    assert "tesseract" in result.method.lower()


def test_native_google_doc_export_text_is_processed():
    text = b"Compliance Policy\nGifts above INR 2,000 must be declared within 5 working days."
    result = DocumentProcessor().extract(
        text, "application/vnd.google-apps.document", "Compliance_Policy"
    )
    assert "INR 2,000" in result.text
    assert result.method == "google-drive-doc-export"


def test_employee_handbook_contains_learning_budget_with_page_metadata():
    with zipfile.ZipFile(ARCHIVE) as archive:
        name = next(n for n in archive.namelist() if n.endswith("Employee_Handbook.pdf"))
        content = archive.read(name)
    extracted = DocumentProcessor(ocr_enabled=False).extract(content, "application/pdf", "Employee_Handbook.pdf")
    assert "INR 25,000 per employee" in extracted.text
    budget_pages = [page.page_number for page in extracted.pages if "INR 25,000" in page.text]
    assert budget_pages == [6]
    chunks = TextChunker(1200, 180).split(extracted)
    budget_chunks = [chunk for chunk in chunks if "INR 25,000" in chunk.text]
    assert budget_chunks and budget_chunks[0].page_number == 6


def _sample_scanned_pdf() -> bytes:
    with zipfile.ZipFile(ARCHIVE) as archive:
        name = next(n for n in archive.namelist() if n.endswith("Vendor_Agreement_Scanned.pdf"))
        return archive.read(name)


def test_pdf_size_limit_rejects_oversized_content():
    with pytest.raises(DocumentProcessingError, match="size limit"):
        DocumentProcessor(ocr_enabled=False, pdf_max_bytes=10).extract(
            b"x" * 11, "application/pdf", "oversized.pdf"
        )


def test_pdf_page_limit_rejects_excess_pages():
    document = fitz.open()
    document.new_page()
    document.new_page()
    content = document.tobytes()
    document.close()
    with pytest.raises(DocumentProcessingError, match="page limit"):
        DocumentProcessor(ocr_enabled=False, pdf_max_pages=1).extract(
            content, "application/pdf", "too-many-pages.pdf"
        )


def test_ocr_reports_missing_tesseract_binary(monkeypatch):
    from processing import pdf_processor

    monkeypatch.setattr(pdf_processor.shutil, "which", lambda _name: None)
    with pytest.raises(DocumentProcessingError, match="executable was not found"):
        DocumentProcessor(ocr_enabled=True).extract(
            _sample_scanned_pdf(), "application/pdf", "scanned.pdf"
        )


def test_ocr_reports_missing_language_data(monkeypatch, tmp_path):
    from processing.pdf_processor import PDFProcessor

    monkeypatch.setattr(PDFProcessor, "_find_tessdata", staticmethod(lambda: tmp_path))
    with pytest.raises(DocumentProcessingError, match="language data is missing"):
        DocumentProcessor(ocr_enabled=True).extract(
            _sample_scanned_pdf(), "application/pdf", "scanned.pdf"
        )


def test_ocr_worker_enforces_wall_clock_timeout():
    from processing.pdf_processor import PDFProcessor

    processor = PDFProcessor(ocr_enabled=True, ocr_timeout_seconds=0.001)
    with pytest.raises(DocumentProcessingError, match="exceeded the configured"):
        processor.extract(_sample_scanned_pdf())


def test_ocr_temporary_directory_is_removed_after_timeout(monkeypatch, tmp_path):
    import tempfile

    from processing.pdf_processor import PDFProcessor

    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    processor = PDFProcessor(ocr_enabled=True, ocr_timeout_seconds=0.001)
    with pytest.raises(DocumentProcessingError, match="exceeded the configured"):
        processor.extract(_sample_scanned_pdf())
    assert list(tmp_path.glob("nimbus-ocr-*")) == []


def test_settings_validate_pdf_and_ocr_resource_limits():
    from dataclasses import replace

    from config.settings import Settings

    with pytest.raises(ValueError, match="PDF_MAX_BYTES"):
        replace(Settings(), pdf_max_bytes=101 * 1024 * 1024).validate()
    with pytest.raises(ValueError, match="PDF_MAX_PAGES"):
        replace(Settings(), pdf_max_pages=501).validate()
    with pytest.raises(ValueError, match="OCR_TIMEOUT_SECONDS"):
        replace(Settings(), ocr_timeout_seconds=301).validate()
