from __future__ import annotations

from io import BytesIO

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
        try:
            import pytesseract
            from PIL import Image
        except ImportError as exc:
            raise DocumentProcessingError("OCR was needed but pytesseract/Pillow is not installed.") from exc

        scale = self.ocr_dpi / 72.0
        pixmap = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
        image = Image.open(BytesIO(pixmap.tobytes("png")))
        try:
            return pytesseract.image_to_string(image, lang=self.ocr_language)
        except Exception as exc:
            raise DocumentProcessingError(f"Tesseract OCR failed: {exc}") from exc
