from api.retrieval import (
    attach_citations,
    rerank_retrieval_hits,
    rewrite_query_for_retrieval,
)
from api.schemas import RetrievalHit


def _hit(chunk_id: str, snippet: str, score: float = 0.5) -> RetrievalHit:
    return RetrievalHit(
        chunk_id=chunk_id,
        document_id=f"doc-{chunk_id}",
        project_id="project-1",
        filename=f"{chunk_id}.txt",
        chunk_index=0,
        score=score,
        snippet=snippet,
    )


def test_rewrite_query_expands_automotive_terms() -> None:
    variants = rewrite_query_for_retrieval("补能效率和智驾")

    assert variants[0] == "补能效率和智驾"
    assert "智能驾驶" in variants
    assert "快充" in variants
    assert "800V" in variants


def test_reranker_promotes_term_overlap() -> None:
    hits = [
        _hit("low", "座舱体验和空间舒适", score=0.5),
        _hit("high", "智能驾驶 NOA 和补能效率", score=0.5),
    ]

    reranked = rerank_retrieval_hits(query="智驾补能", hits=hits)

    assert reranked[0].chunk_id == "high"
    assert reranked[0].score > reranked[1].score


def test_attach_citations_adds_stable_labels() -> None:
    cited_hits = attach_citations([_hit("a", "智能驾驶"), _hit("b", "补能效率")])

    assert cited_hits[0].citation_label == "[1]"
    assert cited_hits[0].citation == "[1] a.txt · chunk 0"
    assert cited_hits[1].citation_label == "[2]"
