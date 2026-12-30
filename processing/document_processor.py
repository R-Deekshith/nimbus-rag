from __future__ import annotations

from io import BytesIO
from pathlib import Path

from docx import Document

from models import (
    DocumentProcessingError,
    ExtractedPage,
    ExtractionResult,
    UnsupportedDocumentError,
)
from processing.pdf_processor import PDFProcessor
from processing.text_processor import TextProcessor

GOOGLE_DOC_MIME = "application/vnd.google-apps.document"


class DocumentProcessor:
    def __init__(
        self,
        *,
        ocr_enabled: bool = True,
        ocr_language: str = "eng",
        ocr_dpi: int = 220,
        pdf_max_bytes: int = 25 * 1024 * 1024,
        pdf_max_pages: int = 100,
        ocr_timeout_seconds: float = 45.0,
    ):
        self.pdf = PDFProcessor(
            ocr_enabled=ocr_enabled,
            ocr_language=ocr_language,
            ocr_dpi=ocr_dpi,
            max_pdf_bytes=pdf_max_bytes,
            max_pdf_pages=pdf_max_pages,
            ocr_timeout_seconds=ocr_timeout_seconds,
        )

    def extract(self, content: bytes, mime_type: str, file_name: str) -> ExtractionResult:
        name_ext = Path(file_name).suffix.lower()
        mime = (mime_type or "").lower()
        if mime == "application/pdf" or name_ext == ".pdf":
            return self.pdf.extract(content)
        if mime == GOOGLE_DOC_MIME:
            text, _ = TextProcessor.decode(content)
            return self._plain_text(text, "google-drive-doc-export")
        if mime in {"text/plain", "text/markdown"} or name_ext in {".txt", ".md", ".csv"}:
            text, encoding = TextProcessor.decode(content)
            return self._plain_text(text, f"text:{encoding}")
        if mime in {"application/vnd.openxmlformats-officedocument.wordprocessingml.document"} or name_ext == ".docx":
            return self._docx(content)
        raise UnsupportedDocumentError(f"Unsupported document type: mime_type={mime_type!r}, filename={file_name!r}")

    @staticmethod
    def _plain_text(text: str, method: str) -> ExtractionResult:
        normalized = TextProcessor.normalize(text)
        warnings = [] if normalized else ["Document is empty or contains no extractable text."]
        return ExtractionResult(pages=[ExtractedPage(page_number=None, text=normalized)], method=method, warnings=warnings)

    @staticmethod
    def _docx(content: bytes) -> ExtractionResult:
        try:
            document = Document(BytesIO(content))
        except Exception as exc:
            raise DocumentProcessingError(f"DOCX could not be opened: {exc}") from exc

        sections: list[str] = []
        for paragraph in document.paragraphs:
            value = paragraph.text.strip()
            if value:
                sections.append(value)
        for table_index, table in enumerate(document.tables, start=1):
            sections.append(f"Table {table_index}")
            for row in table.rows:
                cells = [TextProcessor.normalize(cell.text) for cell in row.cells]
                sections.append(" | ".join(cells))
        return DocumentProcessor._plain_text("\n\n".join(sections), "python-docx")
