from __future__ import annotations

from pydantic import BaseModel, Field, field_validator


class AskRequest(BaseModel):
    query: str = Field(min_length=2, max_length=4000)
    top_k: int | None = Field(default=None, ge=1, le=20)
    include_restricted: bool = False

    @field_validator("query")
    @classmethod
    def trim_query(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("query must not be blank")
        return value


class SourceReference(BaseModel):
    page: int | None = None
    section: str | None = None
    chunk_index: int


class SourceDocument(BaseModel):
    source_id: str
    doc_id: str
    file_name: str
    folder_path: str
    source: str
    web_view_link: str | None = None
    references: list[SourceReference]


class AskResponse(BaseModel):
    answer: str
    sources: list[SourceDocument]
    retrieved_chunks: list[dict]
    retrieval: dict
    cached: bool = False


class SyncResponse(BaseModel):
    sync_id: str
    source: str
    files_discovered: int
    files_added: int
    files_updated: int
    files_renamed: int
    files_deleted: int
    files_promoted: int = 0
    files_skipped: int
    processing_failures: int
    chunks_created: int
    details: list[dict]


class HealthResponse(BaseModel):
    status: str
    app: str
    components: dict
    counts: dict
    warnings: list[str] = Field(default_factory=list)


class DocumentListItem(BaseModel):
    file_name: str
    source: str
    folder_path: str = ""
    status: str
    page_count: int | None = None
    indexed_at: str | None = None
    modified_time: str | None = None
    web_view_link: str | None = None
    is_archived: bool = False
    is_restricted: bool = False


class DocumentsResponse(BaseModel):
    documents: list[DocumentListItem]
    counts: dict


class SyncHistoryItem(BaseModel):
    sync_id: str
    started_at: str
    finished_at: str | None = None
    status: str
    source: str | None = None
    files_discovered: int = 0
    files_added: int = 0
    files_updated: int = 0
    files_renamed: int = 0
    files_deleted: int = 0
    files_skipped: int = 0
    processing_failures: int = 0
    chunks_created: int = 0


class SyncHistoryResponse(BaseModel):
    syncs: list[SyncHistoryItem]
