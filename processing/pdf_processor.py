from __future__ import annotations

import os
from pathlib import Path

import pymupdf as fitz

from models import (
    DocumentProcessingError,
    ExtractedPage,
    ExtractionResult,
    PasswordProtectedPDFError,
)
from processing.text_processor import TextProcessor


class PDFProcessor:
    def __init__(self, *, ocr_enabled: bool = True, ocr_language: str = "eng", ocr_dpi: int = 220):
        self.ocr_enabled = ocr_enabled
        self.ocr_language = ocr_language
        self.ocr_dpi = ocr_dpi

    def extract(self, content: bytes) -> ExtractionResult:
        try:
            document = fitz.open(stream=content, filetype="pdf")
        except Exception as exc:
            raise DocumentProcessingError(f"PDF could not be opened: {exc}") from exc

        if document.needs_pass:
            document.close()
            raise PasswordProtectedPDFError("PDF is password-protected; no password was supplied.")

        pages: list[ExtractedPage] = []
        warnings: list[str] = []
        used_ocr = False
        try:
            for number, page in enumerate(document, start=1):
                text = TextProcessor.normalize(page.get_text("text"))
                # Hybrid pages can contain a tiny digital header plus a scanned body; attempt OCR
                # when the native text layer is effectively empty, not only when it is zero bytes.
                if len(text) < 40 and self.ocr_enabled:
                    ocr_text = TextProcessor.normalize(self._ocr_page(page))
                    if ocr_text:
                        if text and text.casefold() not in ocr_text.casefold():
                            text = f"{text}\n{ocr_text}".strip()
                        else:
                            text = ocr_text or text
                        used_ocr = True
                pages.append(ExtractedPage(page_number=number, text=text))
        finally:
            page_count = document.page_count
            document.close()

        if not any(page.text for page in pages):
            warnings.append("No text was extracted from the PDF, including OCR attempts.")
        return ExtractionResult(
            pages=pages,
            method="pymupdf+ tesseract-ocr" if used_ocr else "pymupdf",
            page_count=page_count,
            warnings=warnings,
        )

    def _ocr_page(self, page: fitz.Page) -> str:
        """Extract OCR text with PyMuPDF's Tesseract integration (no Python image bridge)."""
        tessdata = self._find_tessdata()
        languages = tuple(part.strip() for part in self.ocr_language.split("+") if part.strip())
        missing = [language for language in languages if not (tessdata / f"{language}.traineddata").is_file()]
        if missing:
            raise DocumentProcessingError(
                "Tesseract language data is missing for: " + ", ".join(missing)
            )

        try:
            text_page = page.get_textpage_ocr(
                language=self.ocr_language,
                dpi=self.ocr_dpi,
                full=True,
                tessdata=str(tessdata),
            )
            return page.get_text("text", textpage=text_page)
        except Exception as exc:
            raise DocumentProcessingError(f"Tesseract OCR failed: {exc}") from exc

    @staticmethod
    def _find_tessdata() -> Path:
        configured = os.getenv("TESSDATA_PREFIX")
        candidates = [
            Path(configured).expanduser() if configured else None,
            Path("/opt/homebrew/share/tessdata"),
            Path("/opt/homebrew/share/tesseract-ocr/5/tessdata"),
            Path("/usr/local/share/tessdata"),
            Path("/usr/local/share/tesseract-ocr/5/tessdata"),
            Path("/usr/share/tesseract-ocr/5/tessdata"),
            Path("/usr/share/tesseract-ocr/4.00/tessdata"),
            Path("/usr/share/tessdata"),
        ]
        for candidate in candidates:
            if candidate is not None and candidate.is_dir():
                return candidate
        raise DocumentProcessingError(
            "Tesseract language data was not found. Install the required language packs "
            "or set TESSDATA_PREFIX to the tessdata directory."
        )
