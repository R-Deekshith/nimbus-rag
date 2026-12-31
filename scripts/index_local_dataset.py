from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from config.settings import Settings
from connectors.local_dataset import LocalDatasetConnector
from database.repository import SQLiteRepository
from embedding.embedder import SentenceTransformerEmbedder
from processing.chunker import TextChunker
from processing.document_processor import DocumentProcessor
from search.vector_store import PersistentVectorStore
from services.sync_service import DriveSyncService


def main() -> None:
    parser = argparse.ArgumentParser(description="Index local Nimbus sample data (offline test mode, not Google Drive).")
    parser.add_argument("--root", type=Path, default=Path("sample_data/nimbus_sample_data/drive_upload"))
    args = parser.parse_args()
    settings = Settings.from_env()
    settings.prepare_directories()
    dataset_root = args.root if args.root.is_absolute() else ROOT / args.root
    connector = LocalDatasetConnector(dataset_root)
    repository = SQLiteRepository(settings.sqlite_path)
    store = PersistentVectorStore(settings.faiss_index_path, settings.embedding_dimension)
    embedder = SentenceTransformerEmbedder(settings.embedding_model, settings.embedding_device, settings.embedding_batch_size)
    sync = DriveSyncService(
        settings, connector, repository,
        DocumentProcessor(
            ocr_enabled=settings.ocr_enabled,
            ocr_language=settings.ocr_language,
            ocr_dpi=settings.ocr_dpi,
            pdf_max_bytes=settings.pdf_max_bytes,
            pdf_max_pages=settings.pdf_max_pages,
            ocr_timeout_seconds=settings.ocr_timeout_seconds,
        ),
        TextChunker(settings.chunk_size, settings.chunk_overlap), embedder, store,
    )
    print(sync.sync())


if __name__ == "__main__":
    main()
