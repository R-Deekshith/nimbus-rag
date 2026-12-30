from __future__ import annotations

import re
import unicodedata


class TextProcessor:
    """Encoding-tolerant text decoding and conservative normalization."""

    ENCODINGS = ("utf-8-sig", "utf-8", "cp1252", "latin-1")

    @classmethod
    def decode(cls, content: bytes) -> tuple[str, str]:
        for encoding in cls.ENCODINGS:
            try:
                return content.decode(encoding), encoding
            except UnicodeDecodeError:
                continue
        # latin-1 maps every byte; this is a defensive fallback in case the list changes.
        return content.decode("latin-1", errors="replace"), "latin-1-replace"

    @staticmethod
    def normalize(text: str) -> str:
        text = unicodedata.normalize("NFC", text)
        text = text.replace("\x00", "").replace("\ufeff", "")
        text = text.replace("\u00a0", " ").replace("\u200b", "")
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        # Remove line-end hyphenation while preserving ordinary hyphenated words.
        text = re.sub(r"(?<=\w)-\s*\n\s*(?=\w)", "", text)
        lines = [re.sub(r"[\t\f\v ]+", " ", line).strip() for line in text.split("\n")]
        normalized = "\n".join(lines)
        normalized = re.sub(r"\n{3,}", "\n\n", normalized)
        return normalized.strip()
