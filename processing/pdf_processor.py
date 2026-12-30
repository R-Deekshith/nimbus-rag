from __future__ import annotations

import multiprocessing as mp
import os
import shutil
import signal
import tempfile
from pathlib import Path
from typing import Any

import pymupdf as fitz

from models import (
    DocumentProcessingError,
    ExtractedPage,
    ExtractionResult,
    PasswordProtectedPDFError,
)
from processing.text_processor import TextProcessor


def _ocr_pages_worker(
    connection: Any,
    content: bytes,
    page_indexes: list[int],
    language: str,
    dpi: int,
    tessdata: str,
    temporary_directory: str,
) -> None:
    """Run PyMuPDF/Tesseract OCR in a process group that can be killed on timeout."""
    try:
        # Tesseract is launched by MuPDF. A dedicated process group lets the parent
        # terminate the worker and any Tesseract child processes together.
        os.setsid()
        os.environ["TMPDIR"] = temporary_directory
        tempfile.tempdir = temporary_directory
        document = fitz.open(stream=content, filetype="pdf")
        try:
            results: dict[int, str] = {}
            for page_index in page_indexes:
                page = document.load_page(page_index)
                text_page = page.get_textpage_ocr(
                    language=language,
                    dpi=dpi,
                    full=True,
                    tessdata=tessdata,
                )
                results[page_index] = page.get_text("text", textpage=text_page)
        finally:
            document.close()
        connection.send((True, results))
    except Exception as exc:  # noqa: BLE001 - serialize all native PyMuPDF/Tesseract failures to the parent
        try:
            connection.send((False, f"{type(exc).__name__}: {exc}"))
        except (BrokenPipeError, EOFError, OSError):
            pass
    finally:
        connection.close()


class PDFProcessor:
    def __init__(
        self,
        *,
        ocr_enabled: bool = True,
        ocr_language: str = "eng",
        ocr_dpi: int = 220,
        max_pdf_bytes: int = 25 * 1024 * 1024,
        max_pdf_pages: int = 100,
        ocr_timeout_seconds: float = 45.0,
    ):
        self.ocr_enabled = ocr_enabled
        self.ocr_language = ocr_language
        self.ocr_dpi = ocr_dpi
        self.max_pdf_bytes = max_pdf_bytes
        self.max_pdf_pages = max_pdf_pages
        self.ocr_timeout_seconds = ocr_timeout_seconds

        if self.max_pdf_bytes < 1 or self.max_pdf_pages < 1:
            raise ValueError("PDF size and page limits must be positive")
        if not 72 <= self.ocr_dpi <= 300:
            raise ValueError("OCR_DPI must be between 72 and 300")
        if not 0 < self.ocr_timeout_seconds <= 300:
            raise ValueError("OCR_TIMEOUT_SECONDS must be greater than 0 and at most 300")

    def extract(self, content: bytes) -> ExtractionResult:
        if len(content) > self.max_pdf_bytes:
            raise DocumentProcessingError(
                f"PDF exceeds the configured size limit ({self.max_pdf_bytes} bytes)."
            )

        try:
            document = fitz.open(stream=content, filetype="pdf")
        except Exception as exc:
            raise DocumentProcessingError(f"PDF could not be opened: {exc}") from exc

        if document.needs_pass:
            document.close()
            raise PasswordProtectedPDFError("PDF is password-protected; no password was supplied.")

        page_count = document.page_count
        if page_count > self.max_pdf_pages:
            document.close()
            raise DocumentProcessingError(
                f"PDF exceeds the configured page limit ({self.max_pdf_pages} pages)."
            )

        page_texts: list[str] = []
        ocr_indexes: list[int] = []
        try:
            for page_index, page in enumerate(document):
                text = TextProcessor.normalize(page.get_text("text"))
                page_texts.append(text)
                # Hybrid pages may contain a tiny digital header and a scanned body.
                if len(text) < 40 and self.ocr_enabled:
                    ocr_indexes.append(page_index)
        finally:
            document.close()

        used_ocr = False
        if ocr_indexes:
            ocr_results = self._run_bounded_ocr(content, ocr_indexes)
            for page_index, raw_ocr_text in ocr_results.items():
                ocr_text = TextProcessor.normalize(raw_ocr_text)
                if not ocr_text:
                    continue
                original_text = page_texts[page_index]
                if original_text and original_text.casefold() not in ocr_text.casefold():
                    page_texts[page_index] = f"{original_text}\n{ocr_text}".strip()
                else:
                    page_texts[page_index] = ocr_text or original_text
                used_ocr = True

        pages = [
            ExtractedPage(page_number=number, text=text)
            for number, text in enumerate(page_texts, start=1)
        ]
        warnings = []
        if not any(page.text for page in pages):
            warnings.append("No text was extracted from the PDF, including OCR attempts.")
        return ExtractionResult(
            pages=pages,
            method="pymupdf+tesseract-ocr" if used_ocr else "pymupdf",
            page_count=page_count,
            warnings=warnings,
        )

    def _run_bounded_ocr(self, content: bytes, page_indexes: list[int]) -> dict[int, str]:
        if not shutil.which("tesseract"):
            raise DocumentProcessingError(
                "Tesseract OCR executable was not found on PATH. Install Tesseract or disable OCR."
            )

        tessdata = self._find_tessdata()
        languages = tuple(part.strip() for part in self.ocr_language.split("+") if part.strip())
        if not languages:
            raise DocumentProcessingError("OCR_LANGUAGE must name at least one Tesseract language.")
        missing = [
            language
            for language in languages
            if not (tessdata / f"{language}.traineddata").is_file()
        ]
        if missing:
            raise DocumentProcessingError(
                "Tesseract language data is missing for: " + ", ".join(missing)
            )

        context = mp.get_context("spawn")
        receiving_connection, sending_connection = context.Pipe(duplex=False)
        with tempfile.TemporaryDirectory(prefix="nimbus-ocr-") as temporary_directory:
            process = context.Process(
                target=_ocr_pages_worker,
                args=(
                    sending_connection,
                    content,
                    page_indexes,
                    self.ocr_language,
                    self.ocr_dpi,
                    str(tessdata),
                    temporary_directory,
                ),
                name="nimbus-pdf-ocr",
            )
            started = False
            try:
                process.start()
                started = True
                sending_connection.close()
                process.join(self.ocr_timeout_seconds)
                if process.is_alive():
                    self._terminate_ocr_process_group(process)
                    raise DocumentProcessingError(
                        f"PDF OCR exceeded the configured {self.ocr_timeout_seconds:g}-second time limit."
                    )
                if receiving_connection.poll():
                    succeeded, payload = receiving_connection.recv()
                    if not succeeded:
                        raise DocumentProcessingError(f"Tesseract OCR failed: {payload}")
                    return payload
                raise DocumentProcessingError(
                    f"PDF OCR worker exited without a result (exit code {process.exitcode})."
                )
            except DocumentProcessingError:
                raise
            except Exception as exc:
                raise DocumentProcessingError(f"PDF OCR worker could not complete: {exc}") from exc
            finally:
                if process.is_alive():
                    self._terminate_ocr_process_group(process)
                receiving_connection.close()
                sending_connection.close()
                if started:
                    process.close()

    @staticmethod
    def _terminate_ocr_process_group(process: mp.Process) -> None:
        if not process.is_alive():
            process.join()
            return
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except (ProcessLookupError, PermissionError, OSError):
            process.terminate()
        process.join(1.0)
        if process.is_alive():
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError, OSError):
                process.kill()
            process.join()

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
