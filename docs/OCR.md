# Nimbus RAG — PDF and OCR Requirements

## Supported path

- Native-text PDFs are extracted directly with PyMuPDF; OCR is skipped when the page contains useful native text.
- Pages with fewer than 40 normalized native-text characters are candidates for OCR.
- OCR uses PyMuPDF Page.get_textpage_ocr and the system Tesseract executable. Pillow and pytesseract are not part of the runtime path.
- The Docker image currently includes English (eng) and orientation/script detection (osd) data. OCR_LANGUAGE may list another language only after its traineddata file is installed.

## Resource controls

| Setting | Default | Validation |
|---|---:|---|
| PDF_MAX_BYTES | 26214400 (25 MiB) | 1 byte to 100 MiB |
| PDF_MAX_PAGES | 100 | 1 to 500 |
| OCR_DPI | 220 | 72 to 300 |
| OCR_TIMEOUT_SECONDS | 45 seconds | greater than 0, maximum 300 seconds |

The PDFProcessor constructor uses the same size, page, DPI and timeout defaults. When a page needs OCR, a dedicated spawned worker is placed in its own process group. The parent enforces the deadline, sends TERM and then KILL if necessary, closes process handles and removes the worker's private temporary directory. Tesseract must be found on PATH; every requested .traineddata file must exist before the worker starts. The Google Drive connector rejects a PDF whose Drive metadata size exceeds the cap before requesting file content, and enforces the limit again after each bounded transfer chunk when metadata is missing or inaccurate.

## Host prerequisites

macOS (Homebrew): install Tesseract and required language packs, then verify tesseract --version and tesseract --list-langs.

Docker: the backend image installs tesseract-ocr plus English and OSD data. Non-default languages must be deliberately installed in the Dockerfile and included in image regression checks.

## Verification

The regression suite covers oversized input, page count, malformed PDFs, missing Tesseract, missing language data, OCR timeout, temporary-directory cleanup and settings validation. The isolated Docker smoke test verified the scanned Kaveri Logistics agreement (Vendor_Agreement_Scanned.pdf, page 1) and native-text PDF extraction in a non-root, read-only container.

See VERIFICATION_REPORT.md for latest test counts. Do not expose OCR to arbitrary public traffic without rate limits, concurrency control and resource planning.
