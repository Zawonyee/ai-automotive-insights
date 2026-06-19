from pathlib import Path

from api.ingestion import chunk_text, clean_text, parse_document
from api.vector_index import (
    ChromaVectorStore,
    HashingEmbeddingProvider,
    LocalJsonVectorStore,
    OpenAIEmbeddingProvider,
    compute_text_hash,
    cosine_similarity,
    embed_text,
    get_embedding_provider,
    get_vector_store,
)


def test_clean_text_preserves_paragraphs() -> None:
    text = clean_text("第一段   内容\r\n\r\n\r\n第二段\t内容")

    assert text == "第一段 内容\n\n第二段 内容"


def test_chunk_text_uses_overlap() -> None:
    chunks = chunk_text("0123456789" * 30, chunk_size=100, overlap=20)

    assert len(chunks) == 4
    assert chunks[0][-20:] == chunks[1][:20]


def test_parse_text_document() -> None:
    text, parser = parse_document("report.txt", "新能源 SUV 竞品".encode("utf-8"))

    assert parser == "plain_text"
    assert "新能源 SUV" in text


def test_parse_csv_document() -> None:
    text, parser = parse_document("cars.csv", b"name,price\nModel Y,26.64")

    assert parser == "csv"
    assert "Model Y" in text


def test_unsupported_document_returns_empty_text() -> None:
    text, parser = parse_document("archive.zip", b"fake")

    assert text == ""
    assert parser == "unsupported"


def test_safe_pipeline_paths_are_ignored() -> None:
    gitignore = Path(".gitignore").read_text(encoding="utf-8")

    assert "data/uploads/" in gitignore
    assert "data/knowledge_base/" in gitignore


def test_vector_embedding_is_deterministic_and_normalized() -> None:
    first = embed_text("智能驾驶 智能座舱")
    second = embed_text("智能驾驶 智能座舱")

    assert first == second
    assert round(cosine_similarity(first, second), 4) == 1.0


def test_text_hash_normalizes_whitespace() -> None:
    assert compute_text_hash("智能驾驶\n\n体验") == compute_text_hash("智能驾驶 体验")


def test_embedding_provider_returns_dense_vectors() -> None:
    provider = HashingEmbeddingProvider(dimensions=16)

    vectors = provider.embed_documents(["智能驾驶", "智能座舱"])

    assert len(vectors) == 2
    assert len(vectors[0]) == 16
    assert provider.embed_query("智能驾驶") == vectors[0]


def test_vector_store_provider_defaults_to_local_json(monkeypatch) -> None:
    monkeypatch.delenv("VECTOR_STORE_PROVIDER", raising=False)

    assert isinstance(get_vector_store(), LocalJsonVectorStore)


def test_vector_store_provider_can_select_chroma(monkeypatch) -> None:
    monkeypatch.setenv("VECTOR_STORE_PROVIDER", "chroma")

    assert isinstance(get_vector_store(), ChromaVectorStore)


def test_embedding_provider_can_select_openai(monkeypatch) -> None:
    monkeypatch.setenv("EMBEDDING_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")

    provider = get_embedding_provider()

    assert isinstance(provider, OpenAIEmbeddingProvider)
    assert provider.model == "text-embedding-3-small"
