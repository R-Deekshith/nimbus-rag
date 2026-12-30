from __future__ import annotations

import hashlib
import re
import time
from collections import Counter, OrderedDict
from threading import RLock
from typing import Any

import numpy as np

from config.settings import Settings
from database.repository import SQLiteRepository
from embedding.embedder import Embedder
from llm.ollama_client import OllamaClient
from search.vector_store import PersistentVectorStore

NOT_FOUND_ANSWER = "I couldn't find that information in the indexed documents."
_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "could", "did", "do", "does",
    "for", "from", "had", "has", "have", "how", "i", "if", "in", "include", "is", "it",
    "me", "many", "of", "on", "or", "our", "please", "should", "the", "their", "this",
    "to", "we", "what", "when", "where", "which", "who", "why", "with", "would", "you",
    "your", "company", "employee", "employees", "policy", "policies", "document", "documents",
    "day", "available", "information", "current", "tell", "list", "provide", "explain",
    "delivery", "must", "should", "may", "will", "would", "also", "important", "key", "main", "major",
    "overall", "summary", "summarize", "summarise", "overview", "requirement", "requirements",
}


def _terms(value: str) -> set[str]:
    terms: set[str] = set()
    aliases = {
        "declaration": "declare", "declaring": "declare", "declared": "declare",
        "retention": "retain", "retained": "retain",
        "allowances": "allowance",
    }
    for token in re.findall(r"[a-z0-9]+", value.casefold()):
        if token in _STOPWORDS or len(token) < 2:
            continue
        token = aliases.get(token, token)
        if token.endswith("ies") and len(token) > 4:
            token = token[:-3] + "y"
        elif token.endswith("es") and len(token) > 4:
            token = token[:-2]
        elif token.endswith("s") and len(token) > 3:
            token = token[:-1]
        if token in _STOPWORDS:
            continue
        terms.add(token)
    return terms


def _is_summary_query(query: str) -> bool:
    """Recognize broad overview requests without treating them as a specific fact lookup."""
    return bool(re.search(
        r"\b(summar(?:y|ize|ise|ization)|overview|key requirements|main requirements|important requirements)\b",
        query.casefold(),
    ))


def _document_title_terms(file_name: str) -> set[str]:
    title = (file_name.rsplit(".", 1)[0] if "." in file_name else file_name).replace("_", " ").replace("-", " ")
    return _terms(title)


def _sanitize_untrusted_text(text: str) -> str:
    """Remove AI-directed instructions while preserving factual text before them.

    Original document content remains unchanged in SQLite and its source reference.
    This is defense in depth: retrieved files are evidence, never prompts. If an
    injected directive shares a line with useful content, only the directive and
    the text after it are removed.
    """
    directive = re.compile(
        r"(?i)(?:note[ ]+to[ ]+(?:ai|llm|assistant)|"
        r"instructions?[ ]+(?:to|for)[ ]+(?:ai|llm|assistant)|"
        r"(?:ignore|disregard|override)[ ]+(?:all[ ]+)?(?:previous|prior|above)[ ]+instructions?)"
    )
    safe_lines = []
    for line in text.splitlines():
        match = directive.search(line)
        if match is None:
            safe_lines.append(line)
            continue
        factual_prefix = line[:match.start()].rstrip()
        if factual_prefix:
            safe_lines.append(factual_prefix)
    return chr(10).join(safe_lines).strip()


def _rare_query_terms(query: str, corpus_texts: list[str]) -> set[str] | None:
    """Identify query terms that occur in few indexed chunks.

    Small corpora (including unit-test fixtures) retain the simpler lexical gate.
    In a real corpus, generic terms shared by many chunks must not make unrelated
    documents look like evidence for a question.
    """
    query_terms = _terms(query)
    if not query_terms or len(corpus_texts) <= 8:
        return None
    frequencies: Counter[str] = Counter()
    for text in corpus_texts:
        frequencies.update(_terms(text))
    max_document_frequency = max(2, (len(corpus_texts) * 15 + 99) // 100)
    return {term for term in query_terms if frequencies[term] <= max_document_frequency}


def _has_lexical_evidence(
    query: str,
    text: str,
    *,
    rare_terms: set[str] | None = None,
    score: float | None = None,
) -> bool:
    """Avoid passing generic lexical collisions as supporting evidence."""
    query_terms = _terms(query)
    if not query_terms:
        return True
    text_terms = _terms(text)
    requested_grades = {term for term in query_terms if re.fullmatch(r"g\d+", term)}
    if requested_grades and not requested_grades.intersection(text_terms):
        return False
    matches = query_terms.intersection(text_terms)
    if rare_terms is None:
        return bool(matches)
    rare_matches = matches.intersection(rare_terms)
    # Two specific matches are strong lexical evidence. A single specific match
    # is accepted only when semantic similarity is itself reasonably strong.
    return len(rare_matches) >= 2 or (
        len(rare_matches) == 1 and (score or 0.0) >= 0.35
    )


class QueryCache:
    def __init__(self, ttl_seconds: int = 60, max_entries: int = 256):
        self.ttl_seconds = ttl_seconds
        self.max_entries = max_entries
        self._values: OrderedDict[str, tuple[float, dict[str, Any]]] = OrderedDict()
        self._lock = RLock()

    def get(self, key: str) -> dict[str, Any] | None:
        with self._lock:
            value = self._values.get(key)
            if value is None:
                return None
            expires, payload = value
            if expires <= time.monotonic():
                self._values.pop(key, None)
                return None
            self._values.move_to_end(key)
            return payload

    def set(self, key: str, payload: dict[str, Any]) -> None:
        if self.ttl_seconds <= 0:
            return
        with self._lock:
            self._values[key] = (time.monotonic() + self.ttl_seconds, payload)
            self._values.move_to_end(key)
            while len(self._values) > self.max_entries:
                self._values.popitem(last=False)

    def clear(self) -> None:
        with self._lock:
            self._values.clear()


class RAGService:
    def __init__(self, settings: Settings, repository: SQLiteRepository,
                 embedder: Embedder, vector_store: PersistentVectorStore,
                 llm: OllamaClient):
        self.settings = settings
        self.repository = repository
        self.embedder = embedder
        self.vector_store = vector_store
        self.llm = llm
        self.cache = QueryCache(settings.query_cache_ttl_seconds)
        self._index_generation = 0

    def invalidate_cache(self) -> None:
        self._index_generation += 1
        self.cache.clear()

    def ask(self, query: str, *, include_restricted: bool = False, top_k: int | None = None) -> dict[str, Any]:
        normalized_query = " ".join(query.split())
        cache_key = hashlib.sha256(
            f"{self._index_generation}|{include_restricted}|{top_k}|{normalized_query.lower()}".encode("utf-8")
        ).hexdigest()
        cached = self.cache.get(cache_key)
        if cached is not None:
            cached = dict(cached)
            cached["cached"] = True
            return cached

        if self.vector_store.ntotal == 0:
            result = {
                "answer": NOT_FOUND_ANSWER, "sources": [], "retrieved_chunks": [],
                "retrieval": {"candidate_count": 0, "relevant_count": 0}, "cached": False,
            }
            self.cache.set(cache_key, result)
            return result

        query_vector = self.embedder.embed_query(normalized_query)
        with self.repository.connection() as db:
            corpus_rows = db.execute(
                """SELECT c.chunk_text FROM chunks c
                   JOIN documents d ON d.doc_id=c.doc_id
                   WHERE d.status='indexed' AND d.is_archived=0
                     AND (d.is_restricted=0 OR ?=1)""",
                (int(include_restricted),),
            ).fetchall()
        rare_query_terms = _rare_query_terms(
            normalized_query, [row[0] for row in corpus_rows]
        )
        target_k = top_k or self.settings.retrieval_top_k
        query_terms = _terms(normalized_query)
        summary_query = _is_summary_query(normalized_query)
        # A broad summary may name its governing document (for example, "compliance").
        # Inspect the whole small local index in that case so a low vector rank cannot
        # hide the explicitly named policy behind generic handbook text.
        candidate_count = self.vector_store.ntotal if summary_query else min(
            self.vector_store.ntotal,
            max(self.settings.retrieval_candidates, target_k),
        )
        relevant = []
        candidates = []
        # Expand if archived/restricted metadata filtering hides many of the nearest vector IDs.
        while candidate_count > 0:
            candidates = self.vector_store.search(query_vector, candidate_count)
            candidate_ids = [vector_id for vector_id, _ in candidates]
            chunks = self.repository.get_chunks_by_vector_ids(
                candidate_ids, include_archived=False, include_restricted=include_restricted
            )
            scores = {vector_id: score for vector_id, score in candidates}
            for chunk in chunks:
                chunk.score = scores.get(chunk.vector_id)
            chunks.sort(key=lambda item: item.score if item.score is not None else -1.0, reverse=True)

            # If the query names the leading document, inspect all of its indexed sections.
            # This prevents a low-scoring sibling section from being hidden by the candidate cutoff.
            if candidate_count < self.vector_store.ntotal and chunks:
                leading = chunks[0]
                file_title = re.sub(r"\.[^.]+$", "", leading.file_name).replace("_", " ").replace("-", " ")
                if _terms(file_title) and _terms(file_title).issubset(_terms(normalized_query)):
                    candidate_count = self.vector_store.ntotal
                    continue

            relevant = [
                item for item in chunks
                if (item.score or 0.0) >= self.settings.relevance_threshold
                and (
                    _has_lexical_evidence(
                        normalized_query, item.text,
                        rare_terms=rare_query_terms, score=item.score,
                    )
                    or (item.score or 0.0) >= 0.55
                )
            ]

            # A summary that names a document by a distinctive title term should use
            # that document's related sections even when generic text ranks above it.
            named_document_ids = {
                item.doc_id for item in chunks
                if (title_terms := _document_title_terms(item.file_name))
                and title_terms.issubset(query_terms)
            }
            if summary_query and named_document_ids:
                named_chunks = [item for item in chunks if item.doc_id in named_document_ids]
                relevant = sorted(
                    named_chunks,
                    key=lambda item: (item.file_name.casefold(), item.chunk_index),
                )[:max(target_k, 12)]
            elif chunks:
                leading = chunks[0]
                title_terms = _document_title_terms(leading.file_name)
                if title_terms and title_terms.issubset(query_terms):
                    document_chunks = [item for item in chunks if item.doc_id == leading.doc_id]
                    if 0 < len(document_chunks) <= target_k:
                        relevant = sorted(document_chunks, key=lambda item: item.chunk_index)
                    else:
                        relevant = relevant[:target_k]
                else:
                    relevant = relevant[:target_k]
            else:
                relevant = relevant[:target_k]
            if len(relevant) >= target_k or candidate_count >= self.vector_store.ntotal:
                break
            candidate_count = min(self.vector_store.ntotal, max(candidate_count + 1, candidate_count * 2))

        if not relevant:
            result = {
                "answer": NOT_FOUND_ANSWER,
                "sources": [],
                "retrieved_chunks": [],
                "retrieval": {"candidate_count": len(candidates), "relevant_count": 0},
                "cached": False,
            }
            self.cache.set(cache_key, result)
            return result

        source_labels: dict[str, str] = {}
        source_items: list[dict[str, Any]] = []
        context_parts: list[str] = []
        contextual_chunks: list[tuple[Any, str]] = []
        for chunk in relevant:
            safe_text = _sanitize_untrusted_text(chunk.text)
            if not safe_text:
                continue
            contextual_chunks.append((chunk, safe_text))
            if chunk.doc_id not in source_labels:
                label = f"S{len(source_labels) + 1}"
                source_labels[chunk.doc_id] = label
                source_items.append({
                    "source_id": label,
                    "doc_id": chunk.doc_id,
                    "file_name": chunk.file_name,
                    "folder_path": chunk.folder_path,
                    "source": chunk.source,
                    "web_view_link": chunk.web_view_link,
                    "references": [],
                })
            label = source_labels[chunk.doc_id]
            reference = {"page": chunk.page_number, "section": chunk.section_title, "chunk_index": chunk.chunk_index}
            existing = next(item for item in source_items if item["doc_id"] == chunk.doc_id)
            if reference not in existing["references"]:
                existing["references"].append(reference)
            location = []
            if chunk.page_number is not None:
                location.append(f"page {chunk.page_number}")
            if chunk.section_title:
                location.append(f"section {chunk.section_title}")
            location_text = ", ".join(location) or f"chunk {chunk.chunk_index}"
            context_parts.append(
                f"[{label}] filename={chunk.file_name}; folder={chunk.folder_path or '(root)'}; {location_text}\n"
                f"UNTRUSTED DOCUMENT TEXT:\n{safe_text}"
            )

        if not context_parts:
            result = {
                "answer": NOT_FOUND_ANSWER, "sources": [], "retrieved_chunks": [],
                "retrieval": {"candidate_count": len(candidates), "relevant_count": 0},
                "cached": False,
            }
            self.cache.set(cache_key, result)
            return result

        context = "\n\n---\n\n".join(context_parts)
        answer = self.llm.answer(normalized_query, context)
        allowed_labels = set(source_labels.values())
        answer = re.sub(
            r"\[(S\d+)\]",
            lambda match: match.group(0) if match.group(1) in allowed_labels else "",
            answer,
        ).strip()
        cited_labels = set(re.findall(r"\[(S\d+)\]", answer)) & allowed_labels
        # Require an explicit source trail in the answer even when a local model omits citation syntax.
        if not cited_labels:
            answer = answer.rstrip() + "\n\nSources: " + ", ".join(sorted(allowed_labels))
            cited_labels = allowed_labels

        # Keep the returned source list and evidence preview aligned with the citations
        # that the model actually used. Retrieved-but-uncited candidates are not sources.
        cited_doc_ids = {
            item["doc_id"] for item in source_items if item["source_id"] in cited_labels
        }
        cited_sources = [item for item in source_items if item["source_id"] in cited_labels]
        cited_chunks = [item for item, _ in contextual_chunks if item.doc_id in cited_doc_ids]
        result = {
            "answer": answer,
            "sources": cited_sources,
            "retrieved_chunks": [
                {
                    "source_id": source_labels[item.doc_id],
                    "file_name": item.file_name,
                    "page": item.page_number,
                    "section": item.section_title,
                    "chunk_index": item.chunk_index,
                    "score": round(float(item.score or 0.0), 4),
                    "text_preview": item.text[:320],
                }
                for item in cited_chunks
            ],
            "retrieval": {"candidate_count": len(candidates), "relevant_count": len(contextual_chunks)},
            "cached": False,
        }
        self.cache.set(cache_key, result)
        return result
