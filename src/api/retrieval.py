"""Lightweight lexical retrieval over the local JSONL knowledge store."""

from __future__ import annotations

import math
import re
from collections import Counter

from sqlalchemy.orm import Session

from api.ingestion import list_recent_chunks
from api.schemas import DocumentChunk, RetrievalHit
from api.vector_index import search_project_vector_index

MAX_INDEXED_CHUNKS = 500
DEFAULT_LIMIT = 5
QUERY_EXPANSIONS = {
    "智驾": ["智能驾驶", "NOA", "辅助驾驶"],
    "智能驾驶": ["智驾", "NOA", "辅助驾驶"],
    "补能": ["充电", "快充", "续航", "800V"],
    "补能效率": ["充电效率", "快充", "续航", "800V"],
    "座舱": ["智能座舱", "车机", "语音交互"],
    "价格": ["售价", "定价", "价格策略"],
    "卖点": ["优势", "差异化", "营销建议"],
    "痛点": ["短板", "弱点", "风险点"],
}


def retrieve_relevant_chunks(
    query: str,
    limit: int = DEFAULT_LIMIT,
    project_id: str | None = None,
    db: Session | None = None,
) -> list[RetrievalHit]:
    """Return the most relevant local chunks for a user query.

    This is intentionally lexical and dependency-free for the MVP. It gives us
    a testable retrieval seam before introducing embeddings, vector stores, or
    rerankers.
    """
    normalized_query = query.strip()
    if not normalized_query:
        return []

    chunks = list_recent_chunks(limit=MAX_INDEXED_CHUNKS, project_id=project_id, db=db)
    rewritten_queries = rewrite_query_for_retrieval(normalized_query)
    expanded_query = " ".join(rewritten_queries)
    query_tokens = _tokenize(expanded_query)
    if not chunks or not query_tokens:
        return []

    tokenized_chunks = [(chunk, _tokenize(chunk.text)) for chunk in chunks]
    document_frequency = _document_frequency(tokenized_chunks)
    total_documents = len(tokenized_chunks)

    scored_hits = [
        _score_chunk(
            chunk=chunk,
            chunk_tokens=chunk_tokens,
            query=normalized_query,
            expanded_query=expanded_query,
            query_tokens=query_tokens,
            document_frequency=document_frequency,
            total_documents=total_documents,
        )
        for chunk, chunk_tokens in tokenized_chunks
    ]
    hits = [hit for hit in scored_hits if hit.score > 0]
    lexical_hits = rerank_retrieval_hits(query=normalized_query, hits=hits)[:limit]
    if db is None or project_id is None:
        return attach_citations(lexical_hits)

    vector_hits = search_project_vector_index(query=expanded_query, project_id=project_id, db=db, limit=limit)
    merged_hits = _merge_hybrid_hits(lexical_hits=lexical_hits, vector_hits=vector_hits, limit=limit)
    return attach_citations(rerank_retrieval_hits(query=normalized_query, hits=merged_hits))


def rewrite_query_for_retrieval(query: str) -> list[str]:
    """Expand domain terms into retrieval-friendly query variants."""
    normalized_query = query.strip()
    if not normalized_query:
        return []

    variants = [normalized_query]
    for term, expansions in QUERY_EXPANSIONS.items():
        if term.lower() in normalized_query.lower():
            variants.extend(expansions)
    return list(dict.fromkeys(variants))


def _score_chunk(
    chunk: DocumentChunk,
    chunk_tokens: list[str],
    query: str,
    expanded_query: str,
    query_tokens: list[str],
    document_frequency: dict[str, int],
    total_documents: int,
) -> RetrievalHit:
    token_counts = Counter(chunk_tokens)
    chunk_length = max(len(chunk_tokens), 1)
    score = 0.0

    for token in query_tokens:
        term_frequency = token_counts.get(token, 0)
        if not term_frequency:
            continue
        idf = math.log((total_documents + 1) / (document_frequency.get(token, 0) + 1)) + 1
        score += (term_frequency / math.sqrt(chunk_length)) * idf

    if query.lower() in chunk.text.lower():
        score += 2.0
    if expanded_query.lower() in chunk.text.lower():
        score += 0.8

    return RetrievalHit(
        chunk_id=chunk.id,
        document_id=chunk.document_id,
        project_id=chunk.project_id,
        filename=chunk.filename,
        chunk_index=chunk.chunk_index,
        score=round(score, 4),
        snippet=_build_snippet(chunk.text, query_tokens),
    )


def _document_frequency(
    tokenized_chunks: list[tuple[DocumentChunk, list[str]]],
) -> dict[str, int]:
    frequency: dict[str, int] = {}
    for _, tokens in tokenized_chunks:
        for token in set(tokens):
            frequency[token] = frequency.get(token, 0) + 1
    return frequency


def _tokenize(text: str) -> list[str]:
    """Tokenize English terms and Chinese characters without extra packages."""
    return [
        match.group(0).lower()
        for match in re.finditer(r"[A-Za-z0-9_]+|[\u4e00-\u9fff]", text)
    ]


def _build_snippet(text: str, query_tokens: list[str], radius: int = 90) -> str:
    lowered_text = text.lower()
    start = 0
    for token in query_tokens:
        index = lowered_text.find(token.lower())
        if index >= 0:
            start = max(index - radius, 0)
            break

    end = min(start + radius * 2, len(text))
    prefix = "..." if start > 0 else ""
    suffix = "..." if end < len(text) else ""
    return f"{prefix}{text[start:end].strip()}{suffix}"


def _merge_hybrid_hits(
    *,
    lexical_hits: list[RetrievalHit],
    vector_hits: list[RetrievalHit],
    limit: int,
) -> list[RetrievalHit]:
    """Merge lexical and vector hits while deduplicating chunk ids."""
    merged: dict[str, RetrievalHit] = {}
    lexical_max = max((hit.score for hit in lexical_hits), default=1.0) or 1.0
    vector_max = max((hit.score for hit in vector_hits), default=1.0) or 1.0

    for hit in lexical_hits:
        merged[hit.chunk_id] = hit.model_copy(update={"score": round((hit.score / lexical_max) * 0.7, 4)})

    for hit in vector_hits:
        vector_score = (hit.score / vector_max) * 0.3
        existing = merged.get(hit.chunk_id)
        if existing is None:
            merged[hit.chunk_id] = hit.model_copy(update={"score": round(vector_score, 4)})
        else:
            merged[hit.chunk_id] = existing.model_copy(update={"score": round(existing.score + vector_score, 4)})

    return sorted(merged.values(), key=lambda hit: hit.score, reverse=True)[:limit]


def rerank_retrieval_hits(*, query: str, hits: list[RetrievalHit]) -> list[RetrievalHit]:
    """Apply a deterministic reranker over already-recalled hits."""
    query_terms = set(_tokenize(" ".join(rewrite_query_for_retrieval(query))))
    if not query_terms:
        return hits

    reranked: list[RetrievalHit] = []
    for hit in hits:
        snippet_terms = set(_tokenize(hit.snippet))
        overlap = len(query_terms & snippet_terms) / max(len(query_terms), 1)
        exact_bonus = 0.15 if query.lower() in hit.snippet.lower() else 0.0
        rerank_score = round(hit.score + overlap * 0.25 + exact_bonus, 4)
        reranked.append(hit.model_copy(update={"score": rerank_score}))
    return sorted(reranked, key=lambda item: item.score, reverse=True)


def attach_citations(hits: list[RetrievalHit]) -> list[RetrievalHit]:
    """Attach stable citation labels to retrieval hits for answer grounding."""
    cited_hits: list[RetrievalHit] = []
    for index, hit in enumerate(hits, start=1):
        label = f"[{index}]"
        cited_hits.append(
            hit.model_copy(
                update={
                    "citation_label": label,
                    "citation": f"{label} {hit.filename} · chunk {hit.chunk_index}",
                }
            )
        )
    return cited_hits
