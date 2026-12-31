from __future__ import annotations

import hmac
import importlib.util
import logging
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, status
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware

from api.schemas import (
    AskRequest,
    AskResponse,
    DocumentsResponse,
    HealthResponse,
    SyncHistoryResponse,
    SyncResponse,
)
from config.settings import Settings
from connectors.google_drive import GoogleDriveConnector
from database.repository import SQLiteRepository
from embedding.embedder import SentenceTransformerEmbedder
from llm.ollama_client import OllamaClient
from processing.chunker import TextChunker
from processing.document_processor import DocumentProcessor
from search.vector_store import PersistentVectorStore
from services.rag_service import RAGService
from services.sync_service import DriveSyncService

logger = logging.getLogger(__name__)


def _authorized(provided: str | None, expected: str | None) -> bool:
    if not expected:
        return True
    return bool(provided) and hmac.compare_digest(provided, expected)


def create_app(settings: Settings | None = None, *, connector: Any | None = None,
               embedder: Any | None = None, llm: Any | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    settings.validate()
    settings.prepare_directories()
    repository = SQLiteRepository(settings.sqlite_path)
    vector_store = PersistentVectorStore(settings.faiss_index_path, settings.embedding_dimension)
    ids, vectors = repository.get_all_embeddings(settings.embedding_dimension)
    vector_store.rebuild(vectors, ids)
    embedder = embedder or SentenceTransformerEmbedder(
        settings.embedding_model, settings.embedding_device, settings.embedding_batch_size
    )
    llm = llm or OllamaClient(
        settings.ollama_base_url, settings.ollama_model,
        settings.ollama_timeout_seconds, settings.ollama_temperature,
    )
    connector = connector or GoogleDriveConnector(settings)
    processor = DocumentProcessor(
        ocr_enabled=settings.ocr_enabled,
        ocr_language=settings.ocr_language,
        ocr_dpi=settings.ocr_dpi,
        pdf_max_bytes=settings.pdf_max_bytes,
        pdf_max_pages=settings.pdf_max_pages,
        ocr_timeout_seconds=settings.ocr_timeout_seconds,
    )
    chunker = TextChunker(settings.chunk_size, settings.chunk_overlap)
    rag = RAGService(settings, repository, embedder, vector_store, llm)
    sync = DriveSyncService(
        settings, connector, repository, processor, chunker, embedder, vector_store,
        on_index_changed=rag.invalidate_cache,
    )

    app = FastAPI(
        title="Nimbus RAG API",
        version="1.0.0",
        description="A Google Drive-connected, document-grounded RAG service.",
    )
    app.state.settings = settings
    app.state.repository = repository
    app.state.vector_store = vector_store
    app.state.embedder = embedder
    app.state.llm = llm
    app.state.connector = connector
    app.state.rag = rag
    app.state.sync = sync

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_allowed_origins),
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "X-API-Key", "X-Restricted-Access-Key"],
    )

    def require_api_key(x_api_key: str | None = Header(default=None, alias="X-API-Key")) -> None:
        if not _authorized(x_api_key, settings.app_api_key):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or missing API key.")

    @app.get("/health", response_model=HealthResponse)
    async def health() -> dict:
        counts = repository.counts()
        drive_configured = bool(
            settings.drive_root_folder_id and
            ((settings.service_account_file and settings.service_account_file.exists()) or
             (settings.oauth_token_file and settings.oauth_token_file.exists()))
        )
        ollama_available = await run_in_threadpool(llm.is_available)
        sentence_transformers_installed = importlib.util.find_spec("sentence_transformers") is not None
        components = {
            "sqlite": True,
            "vector_store": {"available": True, "backend": vector_store.backend, "vectors": vector_store.ntotal},
            "embedding_model": {
                "configured": True,
                "installed": sentence_transformers_installed,
                "model": settings.embedding_model,
                "loaded": getattr(embedder, "_model", None) is not None,
            },
            "ollama": {"available": bool(ollama_available), "model": settings.ollama_model},
            "google_drive": {"credentials_present": drive_configured, "root_folder_configured": bool(settings.drive_root_folder_id)},
            "ocr": {"enabled": settings.ocr_enabled},
        }
        warnings = []
        if not sentence_transformers_installed:
            warnings.append("SentenceTransformers is not installed; real embedding inference is unavailable.")
        if vector_store.backend != "faiss":
            warnings.append("FAISS is not installed; the persistent NumPy fallback is active.")
        if not drive_configured:
            warnings.append("Google Drive credentials or root folder are not configured; live sync is unavailable.")
        if settings.index_restricted and not settings.restricted_access_api_key:
            warnings.append("Restricted indexing is disabled until RESTRICTED_ACCESS_API_KEY is configured.")
        if not ollama_available:
            warnings.append("Ollama is unavailable; /ask can retrieve evidence but cannot generate a grounded LLM answer.")
        ready = ollama_available and drive_configured and sentence_transformers_installed
        if settings.app_host not in {"127.0.0.1", "localhost", "::1"} and not settings.app_api_key:
            warnings.append("API is configured for a non-loopback host without APP_API_KEY authentication.")
        return {"status": "ok" if ready else "degraded", "app": "Nimbus RAG", "components": components, "counts": counts, "warnings": warnings}

    @app.get("/documents", response_model=DocumentsResponse, dependencies=[Depends(require_api_key)])
    async def documents() -> dict:
        # Return document metadata only; chunk text and embeddings never leave the backend.
        visible = []
        for item in repository.list_documents():
            visible.append({
                "file_name": item["file_name"],
                "source": item["source"],
                "folder_path": item["folder_path"],
                "status": item["status"],
                "page_count": item.get("page_count"),
                "indexed_at": item.get("indexed_at"),
                "modified_time": item.get("modified_time"),
                "web_view_link": item.get("web_view_link"),
                "is_archived": item["is_archived"],
                "is_restricted": item["is_restricted"],
            })
        return {"documents": visible, "counts": repository.counts()}

    @app.get("/sync-history", response_model=SyncHistoryResponse,
             dependencies=[Depends(require_api_key)])
    async def sync_history() -> dict:
        return {"syncs": repository.list_sync_runs(limit=10)}

    @app.post("/sync-drive", response_model=SyncResponse, dependencies=[Depends(require_api_key)])
    async def sync_drive() -> dict:
        if not settings.drive_root_folder_id:
            raise HTTPException(status_code=400, detail="Set GOOGLE_DRIVE_ROOT_FOLDER_ID before synchronizing Google Drive.")
        if not isinstance(connector, GoogleDriveConnector):
            raise HTTPException(status_code=400, detail="This application instance is configured with a non-Drive connector.")
        try:
            return await run_in_threadpool(sync.sync)
        except Exception as exc:
            logger.exception("Google Drive synchronization failed")
            message = str(exc)
            if "not authorized" in message.lower() or "credentials" in message.lower():
                raise HTTPException(status_code=401, detail=message) from exc
            if "already running" in message.lower():
                raise HTTPException(status_code=409, detail=message) from exc
            if "HTTP 403" in message or "HTTP 401" in message:
                raise HTTPException(status_code=403, detail=message) from exc
            raise HTTPException(status_code=502, detail=f"Google Drive sync failed: {message}") from exc

    @app.post("/ask", response_model=AskResponse, dependencies=[Depends(require_api_key)])
    async def ask(payload: AskRequest,
                  x_restricted_access_key: str | None = Header(default=None, alias="X-Restricted-Access-Key")) -> dict:
        include_restricted = False
        if payload.include_restricted:
            if not settings.index_restricted or not settings.restricted_access_api_key:
                raise HTTPException(status_code=403, detail="Restricted documents are not enabled for indexing.")
            if not _authorized(x_restricted_access_key, settings.restricted_access_api_key):
                raise HTTPException(status_code=403, detail="Restricted-document authorization is required.")
            include_restricted = True
        try:
            return await run_in_threadpool(
                rag.ask, payload.query, include_restricted=include_restricted, top_k=payload.top_k
            )
        except RuntimeError as exc:
            if "SentenceTransformers is not installed" in str(exc):
                raise HTTPException(status_code=503, detail=str(exc)) from exc
            raise HTTPException(status_code=502, detail=f"RAG generation failed: {exc}") from exc
        except Exception as exc:
            logger.exception("Question answering failed")
            raise HTTPException(status_code=502, detail=f"Question answering failed: {type(exc).__name__}: {exc}") from exc

    frontend_dist = Path(__file__).resolve().parents[1] / "frontend" / "dist"
    frontend_index = frontend_dist / "index.html"
    if frontend_index.is_file():
        from fastapi.staticfiles import StaticFiles
        app.mount("/", StaticFiles(directory=str(frontend_dist), html=True), name="frontend")

    return app


# Importing the app factory must not open or rebuild the production data store.
# The root ASGI entry point (main.py) owns the concrete application instance.
