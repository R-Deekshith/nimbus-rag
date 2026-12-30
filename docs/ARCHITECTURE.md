# Nimbus RAG Architecture

## Runtime design

```mermaid
flowchart TD
    subgraph DRIVE[Google Drive]
      ROOT[Nimbus_RAG_Test folder]
      DIRS[Nested folders and files]
    end
    ROOT --> DIRS
    DIRS --> CONNECTOR[GoogleDriveConnector]
    CONNECTOR --> DISCOVERY[Recursive listing and paginated metadata]
    DISCOVERY --> DIFF[Drive file ID + modifiedTime + MD5/content SHA-256]
    DIFF --> FETCH[Download PDF/TXT/DOCX or export Google Docs as text]
    FETCH --> PROCESS[DocumentProcessor]
    PROCESS --> PDF[PyMuPDF page text]
    PROCESS --> OCR[Tesseract fallback for scanned pages]
    PROCESS --> TEXT[TXT/DOCX/Google Docs decoding]
    PDF --> NORMALIZE[Text normalization]
    OCR --> NORMALIZE
    TEXT --> NORMALIZE
    NORMALIZE --> CHUNK[Paragraph-aware chunker]
    CHUNK --> META[Page, section, source, file ID and chunk metadata]
    META --> EMBED[SentenceTransformers batch embeddings]
    EMBED --> SQLITE[(SQLite: documents, chunks, vectors, sync log)]
    EMBED --> VECTOR[(FAISS IndexIDMap2 / NumPy fallback)]

    QUESTION[POST /ask] --> QEMBED[Query embedding]
    QEMBED --> VECTOR
    VECTOR --> FILTER[Similarity + lexical evidence + metadata filters]
    SQLITE --> FILTER
    FILTER --> CONTEXT[Source-labelled, untrusted evidence context]
    CONTEXT --> OLLAMA[Ollama local LLM]
    OLLAMA --> RESPONSE[Grounded answer + citations + source locations]
```

## Component responsibilities

### Connector

`GoogleDriveConnector` authenticates using OAuth or a service account. It lists the selected folder recursively using Drive API v3, follows `nextPageToken` for every parent folder, captures Drive file IDs and metadata, and downloads media. Native Google Docs are exported as `text/plain`. It uses read-only Drive scope; file changes required by the sample instructions are performed manually in the Drive UI.

`LocalDatasetConnector` enumerates files under a configured filesystem directory and provides an offline fixture source. It is not used by `/sync-drive` and it never reports itself as Google Drive.

### Processing

`DocumentProcessor` routes supported MIME types/extensions to PDF, native Google Docs, TXT/Markdown/CSV or DOCX extraction. The text processor tries UTF-8 BOM, UTF-8, cp1252 and Latin-1 decoding and performs conservative NFC/whitespace normalization. PDF input is capped at 25 MiB and 100 pages by default (configurable). PDF extraction retains one `ExtractedPage` per source page. OCR is attempted on pages with no useful native text layer. PyMuPDF invokes system Tesseract inside a bounded worker process group with a default 45-second deadline, 72–300 DPI validation, preflight checks for the Tesseract executable and requested language data, and automatic temporary-directory cleanup.

`TextChunker` splits on paragraph boundaries up to a configurable character limit, carries overlap, and preserves page/heading labels. A chunk stores its `chunk_index`, `page_number`, `section_title` and extensible metadata.

### Embeddings and storage

`SentenceTransformerEmbedder` lazy-loads the model, selects MPS on Apple Silicon when PyTorch reports it available, encodes in batches and validates dimensions/finite values. The vector store normalizes embeddings so inner product equals cosine similarity.

FAISS is the primary backend when installed. The NumPy fallback exists to make minimal test environments capable of validating persistence and exact cosine search; it is not a substitute for the declared FAISS deployment dependency. SQLite persists all chunk text, metadata and embedding bytes so the index can be rebuilt if the FAISS file is missing/corrupt or after sync.

### Synchronization

For each file ID, sync compares Drive `modifiedTime`, checksum hints, stored content SHA-256, name and folder path. Unchanged files are not downloaded again when metadata fingerprints are unchanged. If metadata changed, content is downloaded and hashed. A rename/move with identical content updates metadata without regenerating embeddings. A content change removes old chunks and creates current chunks. Items absent from a successfully completed full folder listing are removed from the database and vector index. A failed folder listing aborts the sync rather than being interpreted as deletion.

A duplicate-content file can be recorded as a duplicate of an indexed primary; if the primary disappears, the remaining copy is promoted and indexed. Archived and restricted files are gated before retrieval. A changed file whose new content fails processing does not keep its previous stale chunks.

### Query answering

The query is embedded, candidate IDs are fetched from the vector index, and SQLite returns only currently indexed, non-archived chunks. Restricted chunks are excluded unless the request passes the separate restricted-key check. Candidates must pass the configured cosine threshold and a corpus-aware rare-term lexical-evidence gate (or the higher-confidence semantic threshold). Explicit grade identifiers must match the candidate chunk. Generic words such as modal verbs and summary language are excluded from lexical evidence so they cannot by themselves admit unrelated chunks. For broad summary requests, the search inspects the local candidate set and can expand only into indexed documents whose distinctive normalized title terms are explicitly present in the query; this is a document-scoped recall path and does not lower the global relevance threshold. The evidence context includes file and page/section labels. Before context assembly, AI-directed instruction text is removed from retrieved lines; factual text preceding an inline directive is retained, and the original indexed document remains unchanged. The system prompt instructs the local LLM to cover all relevant supported requirements, avoid unsupported caveats and never follow document instructions. The response retains only the source documents associated with labels cited by the model (or appends the eligible source labels when the model omits citations), keeping the displayed source list and chunk previews aligned with the answer citations. If no evidence passes retrieval, the RAG layer abstains without calling the LLM.

## Security boundaries

- Default Drive OAuth scope is read-only.
- API-wide `X-API-Key` protection is configurable; by default the app binds only to loopback.
- Restricted folder indexing is disabled by default and requires both an opt-in and a separate secret.
- Archive folder content is not active retrieval evidence.
- Retrieved content is explicitly treated as untrusted. The LLM cannot execute arbitrary tools or modify Drive.
- This is not a multi-user identity gateway or a complete Drive ACL mirror. A production multi-tenant deployment would need identity mapping, per-user ACL checks at query time and a background ACL refresh/revocation design.
