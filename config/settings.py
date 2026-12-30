from __future__ import annotations

import ipaddress
import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")


def _path(value: str, default: str) -> Path:
    raw = Path(value or default).expanduser()
    return raw if raw.is_absolute() else (PROJECT_ROOT / raw).resolve()


def _csv(value: str, default: str) -> tuple[str, ...]:
    return tuple(item.strip() for item in (value or default).split(",") if item.strip())


@dataclass(frozen=True, slots=True)
class Settings:
    app_env: str = "development"
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    app_api_key: str | None = None
    cors_allowed_origins: tuple[str, ...] = (
        "http://127.0.0.1:3000", "http://localhost:3000",
        "http://127.0.0.1:5173", "http://localhost:5173",
    )
    log_level: str = "INFO"
    data_dir: Path = PROJECT_ROOT / "data"
    sqlite_path: Path = PROJECT_ROOT / "data/nimbus.sqlite3"
    faiss_index_path: Path = PROJECT_ROOT / "data/nimbus.faiss"
    drive_root_folder_id: str | None = None
    oauth_client_secrets_file: Path | None = None
    oauth_token_file: Path = PROJECT_ROOT / ".secrets/token.json"
    service_account_file: Path | None = None
    drive_scopes: tuple[str, ...] = ("https://www.googleapis.com/auth/drive.readonly",)
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_device: str = "auto"
    embedding_dimension: int = 384
    embedding_batch_size: int = 32
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "llama3.2:3b"
    ollama_timeout_seconds: float = 120.0
    ollama_temperature: float = 0.1
    chunk_size: int = 1200
    chunk_overlap: int = 180
    retrieval_top_k: int = 6
    retrieval_candidates: int = 40
    relevance_threshold: float = 0.25
    ocr_enabled: bool = True
    ocr_language: str = "eng"
    ocr_dpi: int = 220
    pdf_max_bytes: int = 25 * 1024 * 1024
    pdf_max_pages: int = 100
    ocr_timeout_seconds: float = 45.0
    index_restricted: bool = False
    restricted_access_api_key: str | None = None
    restricted_folder_names: tuple[str, ...] = ("Restricted",)
    archive_folder_names: tuple[str, ...] = ("Archive",)
    query_cache_ttl_seconds: int = 60

    @classmethod
    def from_env(cls) -> Settings:
        def optional_path(name: str) -> Path | None:
            value = os.getenv(name, "").strip()
            return _path(value, value) if value else None

        data_dir = _path(os.getenv("DATA_DIR", "data"), "data")
        sqlite_path = _path(os.getenv("SQLITE_PATH", "data/nimbus.sqlite3"), "data/nimbus.sqlite3")
        index_path = _path(os.getenv("FAISS_INDEX_PATH", "data/nimbus.faiss"), "data/nimbus.faiss")
        return cls(
            app_env=os.getenv("APP_ENV", "development"),
            app_host=os.getenv("APP_HOST", "127.0.0.1"),
            app_port=int(os.getenv("APP_PORT", "8000")),
            app_api_key=os.getenv("APP_API_KEY") or None,
            cors_allowed_origins=_csv(os.getenv("CORS_ALLOWED_ORIGINS", ""),
                "http://127.0.0.1:3000,http://localhost:3000,http://127.0.0.1:5173,http://localhost:5173"),
            log_level=os.getenv("LOG_LEVEL", "INFO"),
            data_dir=data_dir,
            sqlite_path=sqlite_path,
            faiss_index_path=index_path,
            drive_root_folder_id=os.getenv("GOOGLE_DRIVE_ROOT_FOLDER_ID") or None,
            oauth_client_secrets_file=optional_path("GOOGLE_OAUTH_CLIENT_SECRETS_FILE"),
            oauth_token_file=_path(os.getenv("GOOGLE_OAUTH_TOKEN_FILE", ".secrets/token.json"), ".secrets/token.json"),
            service_account_file=optional_path("GOOGLE_SERVICE_ACCOUNT_FILE"),
            drive_scopes=_csv(os.getenv("GOOGLE_DRIVE_SCOPES", ""), "https://www.googleapis.com/auth/drive.readonly"),
            embedding_model=os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"),
            embedding_device=os.getenv("EMBEDDING_DEVICE", "auto"),
            embedding_dimension=int(os.getenv("EMBEDDING_DIMENSION", "384")),
            embedding_batch_size=int(os.getenv("EMBEDDING_BATCH_SIZE", "32")),
            ollama_base_url=os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/"),
            ollama_model=os.getenv("OLLAMA_MODEL", "llama3.2:3b"),
            ollama_timeout_seconds=float(os.getenv("OLLAMA_TIMEOUT_SECONDS", "120")),
            ollama_temperature=float(os.getenv("OLLAMA_TEMPERATURE", "0.1")),
            chunk_size=int(os.getenv("CHUNK_SIZE", "1200")),
            chunk_overlap=int(os.getenv("CHUNK_OVERLAP", "180")),
            retrieval_top_k=int(os.getenv("RETRIEVAL_TOP_K", "6")),
            retrieval_candidates=int(os.getenv("RETRIEVAL_CANDIDATES", "40")),
            relevance_threshold=float(os.getenv("RELEVANCE_THRESHOLD", "0.25")),
            ocr_enabled=os.getenv("OCR_ENABLED", "true").lower() in {"1", "true", "yes"},
            ocr_language=os.getenv("OCR_LANGUAGE", "eng"),
            ocr_dpi=int(os.getenv("OCR_DPI", "220")),
            pdf_max_bytes=int(os.getenv("PDF_MAX_BYTES", str(25 * 1024 * 1024))),
            pdf_max_pages=int(os.getenv("PDF_MAX_PAGES", "100")),
            ocr_timeout_seconds=float(os.getenv("OCR_TIMEOUT_SECONDS", "45")),
            index_restricted=os.getenv("INDEX_RESTRICTED", "false").lower() in {"1", "true", "yes"},
            restricted_access_api_key=os.getenv("RESTRICTED_ACCESS_API_KEY") or None,
            restricted_folder_names=_csv(os.getenv("RESTRICTED_FOLDER_NAMES", ""), "Restricted"),
            archive_folder_names=_csv(os.getenv("ARCHIVE_FOLDER_NAMES", ""), "Archive"),
            query_cache_ttl_seconds=int(os.getenv("QUERY_CACHE_TTL_SECONDS", "60")),
        )

    def validate(self) -> None:
        host = self.app_host.strip().strip("[]")
        try:
            loopback_host = ipaddress.ip_address(host).is_loopback
        except ValueError:
            loopback_host = host.lower() == "localhost"
        if not loopback_host and (not self.app_api_key or len(self.app_api_key.strip()) < 32):
            raise ValueError(
                "A non-loopback APP_HOST requires an APP_API_KEY of at least 32 characters."
            )
        for origin in self.cors_allowed_origins:
            parsed = urlsplit(origin)
            if (
                origin == "*"
                or parsed.scheme not in {"http", "https"}
                or not parsed.netloc
                or parsed.username is not None
                or parsed.password is not None
                or parsed.path not in {"", "/"}
                or parsed.query
                or parsed.fragment
            ):
                raise ValueError("CORS_ALLOWED_ORIGINS must contain explicit HTTP(S) origins; wildcards are not allowed.")
        if not 1 <= self.app_port <= 65535:
            raise ValueError("APP_PORT must be between 1 and 65535")
        if self.embedding_dimension <= 0 or self.embedding_batch_size <= 0:
            raise ValueError("Embedding dimension and batch size must be positive")
        if self.chunk_size < 100 or self.chunk_overlap < 0 or self.chunk_overlap >= self.chunk_size:
            raise ValueError("CHUNK_SIZE must be >= 100 and CHUNK_OVERLAP must be smaller than CHUNK_SIZE")
        if self.retrieval_top_k < 1 or self.retrieval_candidates < 1:
            raise ValueError("Retrieval candidate and top-k values must be positive")
        if not -1.0 <= self.relevance_threshold <= 1.0:
            raise ValueError("RELEVANCE_THRESHOLD must be between -1 and 1")
        if self.pdf_max_bytes < 1 or self.pdf_max_bytes > 100 * 1024 * 1024:
            raise ValueError("PDF_MAX_BYTES must be between 1 byte and 100 MiB")
        if not 1 <= self.pdf_max_pages <= 500:
            raise ValueError("PDF_MAX_PAGES must be between 1 and 500")
        if not 72 <= self.ocr_dpi <= 300:
            raise ValueError("OCR_DPI must be between 72 and 300")
        if not 0 < self.ocr_timeout_seconds <= 300:
            raise ValueError("OCR_TIMEOUT_SECONDS must be greater than 0 and at most 300")
        if self.query_cache_ttl_seconds < 0:
            raise ValueError("QUERY_CACHE_TTL_SECONDS cannot be negative")

    def prepare_directories(self) -> None:
        self.validate()
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.sqlite_path.parent.mkdir(parents=True, exist_ok=True)
        self.faiss_index_path.parent.mkdir(parents=True, exist_ok=True)
        self.oauth_token_file.parent.mkdir(parents=True, exist_ok=True)
