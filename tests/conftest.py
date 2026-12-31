from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from config.settings import Settings


@pytest.fixture

def settings(tmp_path: Path):
    return replace(
        Settings.from_env(),
        data_dir=tmp_path / "data",
        sqlite_path=tmp_path / "data" / "nimbus.sqlite3",
        faiss_index_path=tmp_path / "data" / "nimbus.faiss",
        oauth_token_file=tmp_path / ".secrets" / "token.json",
        drive_root_folder_id="test-root",
        embedding_dimension=2048,
        chunk_size=800,
        chunk_overlap=100,
        retrieval_top_k=5,
        retrieval_candidates=20,
        relevance_threshold=0.12,
        ocr_enabled=True,
        index_restricted=False,
        restricted_access_api_key=None,
    )
