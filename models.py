from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class DriveFile:
    file_id: str
    name: str
    mime_type: str
    modified_time: str | None = None
    checksum_hint: str | None = None
    folder_path: str = ""
    web_view_link: str | None = None
    parents: tuple[str, ...] = ()
    raw_metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class ExtractedPage:
    page_number: int | None
    text: str


@dataclass(slots=True)
class ExtractionResult:
    pages: list[ExtractedPage]
    method: str
    page_count: int | None = None
    warnings: list[str] = field(default_factory=list)

    @property
    def text(self) -> str:
        return "\n\n".join(page.text for page in self.pages if page.text.strip())


@dataclass(slots=True)
class Chunk:
    chunk_index: int
    text: str
    page_number: int | None = None
    section_title: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class IndexedChunk:
    chunk_id: str
    doc_id: str
    vector_id: int
    chunk_index: int
    text: str
    file_name: str
    folder_path: str
    source: str
    page_number: int | None
    section_title: str | None
    score: float | None = None
    is_archived: bool = False
    is_restricted: bool = False
    web_view_link: str | None = None


class DriveAuthError(RuntimeError):
    pass


class DrivePermissionError(RuntimeError):
    pass


class DocumentProcessingError(RuntimeError):
    pass


class PasswordProtectedPDFError(DocumentProcessingError):
    pass


class UnsupportedDocumentError(DocumentProcessingError):
    pass
