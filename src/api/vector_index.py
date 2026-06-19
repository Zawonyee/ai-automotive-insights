"""Embedding provider and vector store abstractions for RAG retrieval."""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from api.models import KnowledgeChunk
from api.schemas import RetrievalHit

VECTOR_INDEX_DIR = Path("data/vector_index")
CHROMA_PERSIST_DIR = Path(os.getenv("CHROMA_PERSIST_DIR", "data/chroma"))
VECTOR_DIMENSIONS = 256
MAX_VECTOR_INDEXED_CHUNKS = 2000
DEFAULT_VECTOR_STORE_PROVIDER = "local_json"
DEFAULT_EMBEDDING_PROVIDER = "hashing"
DEFAULT_OPENAI_EMBEDDING_MODEL = "text-embedding-3-small"


class EmbeddingProvider(Protocol):
    """Embedding model boundary used by vector stores."""

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed documents into dense vectors."""

    def embed_query(self, text: str) -> list[float]:
        """Embed a query into a dense vector."""


class VectorStore(Protocol):
    """Vector store boundary used by retrieval code."""

    def rebuild_project_index(
        self,
        *,
        project_id: str,
        db: Session,
        max_chunks: int = MAX_VECTOR_INDEXED_CHUNKS,
    ) -> list[VectorIndexEntry]:
        """Rebuild a project index from DB chunks."""

    def search_project_index(
        self,
        *,
        query: str,
        project_id: str,
        db: Session,
        limit: int = 5,
    ) -> list[RetrievalHit]:
        """Search a project index."""

    def load_project_index(self, project_id: str) -> list[VectorIndexEntry] | None:
        """Load index entries when the backing store can expose them."""


@dataclass(frozen=True)
class VectorIndexEntry:
    """One deduplicated vector index row."""

    chunk_id: str
    document_id: str
    project_id: str
    filename: str
    chunk_index: int
    text_hash: str
    text: str
    vector: dict[str, float]


class HashingEmbeddingProvider:
    """Deterministic local embedding provider for tests and offline demos."""

    def __init__(self, dimensions: int = VECTOR_DIMENSIONS) -> None:
        """Create a hashing embedding provider with fixed vector dimensions."""
        self.dimensions = dimensions

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed documents into dense vectors."""
        return [self.embed_query(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        """Embed a query into a dense vector."""
        return _sparse_to_dense(_hashing_vector_sparse(text, self.dimensions), self.dimensions)

    def embed_sparse(self, text: str) -> dict[str, float]:
        """Embed text into a sparse vector for the local JSON store."""
        return _hashing_vector_sparse(text, self.dimensions)


class OpenAIEmbeddingProvider:
    """OpenAI-compatible dense embedding provider for production-like RAG."""

    def __init__(
        self,
        *,
        model: str | None = None,
        base_url: str | None = None,
        api_key: str | None = None,
    ) -> None:
        """Create a lazy OpenAI embedding provider from environment config."""
        self.model = model or os.getenv("OPENAI_EMBEDDING_MODEL", DEFAULT_OPENAI_EMBEDDING_MODEL)
        self.base_url = base_url or os.getenv("OPENAI_BASE_URL") or os.getenv("BASE_API_URL")
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self._client = None

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed documents into dense vectors using an OpenAI-compatible API."""
        return self._embeddings().embed_documents(texts)

    def embed_query(self, text: str) -> list[float]:
        """Embed a query into a dense vector using an OpenAI-compatible API."""
        return self._embeddings().embed_query(text)

    def _embeddings(self):
        """Build the LangChain embedding client lazily to keep offline tests cheap."""
        if not self.api_key:
            raise RuntimeError("OPENAI_API_KEY is required when EMBEDDING_PROVIDER=openai")
        if self._client is None:
            from langchain_openai import OpenAIEmbeddings

            kwargs = {"model": self.model, "api_key": self.api_key}
            if self.base_url:
                kwargs["base_url"] = self.base_url
            self._client = OpenAIEmbeddings(**kwargs)
        return self._client


class LocalJsonVectorStore:
    """Small local JSON vector store used as the default fallback."""

    def __init__(self, embedding_provider: HashingEmbeddingProvider | None = None) -> None:
        """Create a local JSON vector store."""
        self.embedding_provider = embedding_provider or HashingEmbeddingProvider()

    def rebuild_project_index(
        self,
        *,
        project_id: str,
        db: Session,
        max_chunks: int = MAX_VECTOR_INDEXED_CHUNKS,
    ) -> list[VectorIndexEntry]:
        """Rebuild one project's local vector index from persisted DB chunks."""
        entries = _build_entries_from_db(
            project_id=project_id,
            db=db,
            max_chunks=max_chunks,
            embedding_provider=self.embedding_provider,
        )
        index_path = _index_path(project_id)
        index_path.parent.mkdir(parents=True, exist_ok=True)
        index_path.write_text(
            json.dumps([asdict(entry) for entry in entries], ensure_ascii=False),
            encoding="utf-8",
        )
        return entries

    def search_project_index(
        self,
        *,
        query: str,
        project_id: str,
        db: Session,
        limit: int = 5,
    ) -> list[RetrievalHit]:
        """Search a rebuilt local vector index with cosine similarity."""
        normalized_query = query.strip()
        if not normalized_query:
            return []

        entries = self.load_project_index(project_id)
        if entries is None:
            entries = self.rebuild_project_index(project_id=project_id, db=db)

        query_vector = self.embedding_provider.embed_sparse(normalized_query)
        if not query_vector:
            return []

        scored_hits: list[RetrievalHit] = []
        query_tokens = _tokenize(normalized_query)
        for entry in entries:
            score = cosine_similarity(query_vector, entry.vector)
            if score <= 0:
                continue
            scored_hits.append(_hit_from_entry(entry=entry, score=score, query_tokens=query_tokens))

        return sorted(scored_hits, key=lambda hit: hit.score, reverse=True)[:limit]

    def load_project_index(self, project_id: str) -> list[VectorIndexEntry] | None:
        """Load a project vector index from disk if it exists."""
        index_path = _index_path(project_id)
        if not index_path.exists():
            return None
        data = json.loads(index_path.read_text(encoding="utf-8"))
        return [VectorIndexEntry(**entry) for entry in data]


class ChromaVectorStore:
    """Chroma-backed vector store using precomputed embeddings."""

    def __init__(
        self,
        embedding_provider: EmbeddingProvider | None = None,
        persist_dir: Path = CHROMA_PERSIST_DIR,
    ) -> None:
        """Create a Chroma vector store with precomputed embeddings."""
        self.embedding_provider = embedding_provider or HashingEmbeddingProvider()
        self.persist_dir = persist_dir

    def rebuild_project_index(
        self,
        *,
        project_id: str,
        db: Session,
        max_chunks: int = MAX_VECTOR_INDEXED_CHUNKS,
    ) -> list[VectorIndexEntry]:
        """Rebuild one project's Chroma collection from persisted DB chunks."""
        entries = _build_entries_from_db(
            project_id=project_id,
            db=db,
            max_chunks=max_chunks,
            embedding_provider=None,
        )
        collection = self._collection(project_id)
        if entries:
            collection.delete(ids=[entry.chunk_id for entry in entries])
            collection.add(
                ids=[entry.chunk_id for entry in entries],
                embeddings=self.embedding_provider.embed_documents([entry.text for entry in entries]),
                documents=[entry.text for entry in entries],
                metadatas=[
                    {
                        "project_id": entry.project_id,
                        "document_id": entry.document_id,
                        "filename": entry.filename,
                        "chunk_index": entry.chunk_index,
                        "text_hash": entry.text_hash,
                    }
                    for entry in entries
                ],
            )
        return entries

    def search_project_index(
        self,
        *,
        query: str,
        project_id: str,
        db: Session,
        limit: int = 5,
    ) -> list[RetrievalHit]:
        """Search a Chroma collection with provider-generated query embeddings."""
        normalized_query = query.strip()
        if not normalized_query:
            return []

        collection = self._collection(project_id)
        if collection.count() == 0:
            self.rebuild_project_index(project_id=project_id, db=db)
        results = collection.query(
            query_embeddings=[self.embedding_provider.embed_query(normalized_query)],
            n_results=limit,
            include=["documents", "metadatas", "distances"],
        )
        return _hits_from_chroma_results(results=results, query=normalized_query)

    def load_project_index(self, project_id: str) -> list[VectorIndexEntry] | None:
        """Chroma is the backing index, so JSON entries are not exposed."""
        return None

    def _collection(self, project_id: str):
        try:
            import chromadb
        except ImportError as exc:
            raise RuntimeError("chromadb is not installed; install project dependencies first") from exc

        client = chromadb.PersistentClient(path=str(self.persist_dir))
        return client.get_or_create_collection(name=_collection_name(project_id))


def get_embedding_provider() -> EmbeddingProvider:
    """Return the configured embedding provider."""
    provider = os.getenv("EMBEDDING_PROVIDER", DEFAULT_EMBEDDING_PROVIDER).lower()
    if provider in {"openai", "openai_compatible"}:
        return OpenAIEmbeddingProvider()
    return HashingEmbeddingProvider()


def get_vector_store() -> VectorStore:
    """Return the configured vector store provider."""
    provider = os.getenv("VECTOR_STORE_PROVIDER", DEFAULT_VECTOR_STORE_PROVIDER).lower()
    embedding_provider = get_embedding_provider()
    if provider == "chroma":
        return ChromaVectorStore(embedding_provider=embedding_provider)
    return LocalJsonVectorStore(embedding_provider=HashingEmbeddingProvider())


def rebuild_project_vector_index(
    *,
    project_id: str,
    db: Session,
    max_chunks: int = MAX_VECTOR_INDEXED_CHUNKS,
) -> list[VectorIndexEntry]:
    """Rebuild one project's configured vector index from persisted DB chunks."""
    return get_vector_store().rebuild_project_index(project_id=project_id, db=db, max_chunks=max_chunks)


def search_project_vector_index(
    *,
    query: str,
    project_id: str,
    db: Session,
    limit: int = 5,
) -> list[RetrievalHit]:
    """Search the configured project vector index."""
    return get_vector_store().search_project_index(query=query, project_id=project_id, db=db, limit=limit)


def load_project_vector_index(project_id: str) -> list[VectorIndexEntry] | None:
    """Load local project index entries when the provider supports it."""
    return get_vector_store().load_project_index(project_id)


def compute_text_hash(text: str) -> str:
    """Return a stable hash for chunk-level deduplication."""
    normalized = re.sub(r"\s+", " ", text).strip()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def embed_text(text: str, dimensions: int = VECTOR_DIMENSIONS) -> dict[str, float]:
    """Embed text into a deterministic sparse hashing vector."""
    return _hashing_vector_sparse(text, dimensions)


def cosine_similarity(left: dict[str, float], right: dict[str, float]) -> float:
    """Return cosine similarity for normalized sparse vectors."""
    if not left or not right:
        return 0.0
    if len(left) > len(right):
        left, right = right, left
    return sum(value * right.get(index, 0.0) for index, value in left.items())


def _build_entries_from_db(
    *,
    project_id: str,
    db: Session,
    max_chunks: int,
    embedding_provider: HashingEmbeddingProvider | None,
) -> list[VectorIndexEntry]:
    records = db.scalars(
        select(KnowledgeChunk)
        .where(KnowledgeChunk.project_id == project_id)
        .order_by(KnowledgeChunk.created_at.desc(), KnowledgeChunk.chunk_index.asc())
        .limit(max_chunks)
    ).all()

    seen_text_hashes: set[str] = set()
    entries: list[VectorIndexEntry] = []
    for record in records:
        text_hash = compute_text_hash(record.text)
        if text_hash in seen_text_hashes:
            continue
        seen_text_hashes.add(text_hash)
        entries.append(
            VectorIndexEntry(
                chunk_id=record.id,
                document_id=record.document_id,
                project_id=record.project_id,
                filename=record.document.filename,
                chunk_index=record.chunk_index,
                text_hash=text_hash,
                text=record.text,
                vector=embedding_provider.embed_sparse(record.text) if embedding_provider else {},
            )
        )
    return entries


def _hashing_vector_sparse(text: str, dimensions: int = VECTOR_DIMENSIONS) -> dict[str, float]:
    tokens = _tokenize(text)
    if not tokens:
        return {}

    counts = Counter(tokens)
    vector: dict[str, float] = {}
    for token, count in counts.items():
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        index = int.from_bytes(digest[:4], byteorder="big") % dimensions
        sign = 1.0 if digest[4] % 2 == 0 else -1.0
        vector[str(index)] = vector.get(str(index), 0.0) + sign * (1.0 + math.log(count))
    return _normalize_sparse(vector)


def _sparse_to_dense(vector: dict[str, float], dimensions: int) -> list[float]:
    dense = [0.0] * dimensions
    for index, value in vector.items():
        dense[int(index)] = value
    return dense


def _normalize_sparse(vector: dict[str, float]) -> dict[str, float]:
    norm = math.sqrt(sum(value * value for value in vector.values()))
    if norm == 0:
        return {}
    return {index: value / norm for index, value in vector.items()}


def _hit_from_entry(
    *,
    entry: VectorIndexEntry,
    score: float,
    query_tokens: list[str],
) -> RetrievalHit:
    return RetrievalHit(
        chunk_id=entry.chunk_id,
        document_id=entry.document_id,
        project_id=entry.project_id,
        filename=entry.filename,
        chunk_index=entry.chunk_index,
        score=round(score, 4),
        snippet=_build_snippet(entry.text, query_tokens),
    )


def _hits_from_chroma_results(results: dict, query: str) -> list[RetrievalHit]:
    ids = results.get("ids", [[]])[0]
    documents = results.get("documents", [[]])[0]
    metadatas = results.get("metadatas", [[]])[0]
    distances = results.get("distances", [[]])[0]
    query_tokens = _tokenize(query)
    hits: list[RetrievalHit] = []
    for index, chunk_id in enumerate(ids):
        metadata = metadatas[index] or {}
        document = documents[index] or ""
        distance = float(distances[index]) if distances else 1.0
        hits.append(
            RetrievalHit(
                chunk_id=chunk_id,
                document_id=str(metadata.get("document_id", "")),
                project_id=str(metadata.get("project_id", "")),
                filename=str(metadata.get("filename", "")),
                chunk_index=int(metadata.get("chunk_index", 0)),
                score=round(max(0.0, 1.0 - distance), 4),
                snippet=_build_snippet(document, query_tokens),
            )
        )
    return hits


def _tokenize(text: str) -> list[str]:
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


def _index_path(project_id: str) -> Path:
    safe_project_id = re.sub(r"[^A-Za-z0-9._-]+", "_", project_id)
    return VECTOR_INDEX_DIR / f"{safe_project_id}.json"


def _collection_name(project_id: str) -> str:
    safe_project_id = re.sub(r"[^A-Za-z0-9_-]+", "_", project_id)
    return f"automotive_knowledge_{safe_project_id}"[:63]
