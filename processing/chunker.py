from __future__ import annotations

import re

from models import Chunk, ExtractionResult
from processing.text_processor import TextProcessor


class TextChunker:
    """Paragraph-aware chunker that keeps page and heading metadata."""

    def __init__(self, chunk_size: int = 1200, overlap: int = 180):
        if chunk_size < 100:
            raise ValueError("chunk_size must be at least 100 characters")
        if overlap < 0 or overlap >= chunk_size:
            raise ValueError("overlap must be non-negative and smaller than chunk_size")
        self.chunk_size = chunk_size
        self.overlap = overlap

    @staticmethod
    def _is_heading(value: str) -> bool:
        value = value.strip()
        if not value or len(value) > 100 or len(value) < 3:
            return False
        if re.match(r"^(section\s+\d+|chapter\s+\d+|appendix\s+[a-z0-9]+)\b", value, re.IGNORECASE):
            return True
        if value.isupper() and any(ch.isalpha() for ch in value):
            return True
        if value.endswith((".", ";", ",", ":")):
            return False
        return bool(re.match(r"^[A-Z0-9][\w &()/,'’-]{2,}$", value)) and len(value.split()) <= 12

    def split(self, extraction: ExtractionResult) -> list[Chunk]:
        chunks: list[Chunk] = []
        current_parts: list[str] = []
        current_length = 0
        current_page: int | None = None
        current_section: str | None = None

        def emit() -> None:
            nonlocal current_parts, current_length
            text = "\n\n".join(part for part in current_parts if part).strip()
            if text:
                chunks.append(Chunk(
                    chunk_index=len(chunks), text=text, page_number=current_page,
                    section_title=current_section,
                    metadata={"page_number": current_page, "section_title": current_section},
                ))
            current_parts = []
            current_length = 0

        for page in extraction.pages:
            normalized = TextProcessor.normalize(page.text)
            if not normalized:
                continue
            paragraphs = [p.strip() for p in re.split(r"\n\s*\n", normalized) if p.strip()]
            if not paragraphs:
                paragraphs = [normalized]

            for paragraph in paragraphs:
                lines = [line.strip() for line in paragraph.splitlines() if line.strip()]
                heading = next((line for line in lines if self._is_heading(line)), None)
                if heading:
                    if current_parts:
                        emit()
                    current_section = heading

                if len(paragraph) > self.chunk_size:
                    if current_parts:
                        emit()
                    for long_piece in self._split_long(paragraph):
                        chunks.append(Chunk(
                            chunk_index=len(chunks), text=long_piece, page_number=page.page_number,
                            section_title=current_section,
                            metadata={"page_number": page.page_number, "section_title": current_section},
                        ))
                    current_page = page.page_number
                    continue

                if current_page is not None and page.page_number != current_page and current_parts:
                    emit()
                current_page = page.page_number

                if current_length + len(paragraph) + (2 if current_parts else 0) > self.chunk_size:
                    previous_text = "\n\n".join(current_parts)
                    emit()
                    if self.overlap and previous_text:
                        overlap_text = previous_text[-self.overlap:]
                        current_parts = [overlap_text]
                        current_length = len(overlap_text)

                current_parts.append(paragraph)
                current_length += len(paragraph) + (2 if current_length else 0)

        if current_parts:
            emit()
        return chunks

    def _split_long(self, text: str) -> list[str]:
        pieces: list[str] = []
        start = 0
        while start < len(text):
            end = min(start + self.chunk_size, len(text))
            if end < len(text):
                boundary = text.rfind(" ", start + self.chunk_size // 2, end)
                if boundary > start:
                    end = boundary
            piece = text[start:end].strip()
            if piece:
                pieces.append(piece)
            if end >= len(text):
                break
            start = max(start + 1, end - self.overlap)
        return pieces
