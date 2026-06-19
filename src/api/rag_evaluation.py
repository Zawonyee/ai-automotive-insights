"""RAG evaluation helpers for retrieval quality checks.

The first version is intentionally deterministic and dependency-free. It gives
us a CI-friendly baseline before adding LLM-as-judge or external evaluators.
"""

from __future__ import annotations

import json
import os
import re
from statistics import mean

from sqlalchemy.orm import Session

from api.retrieval import retrieve_relevant_chunks
from api.schemas import (
    RagAnswerEvaluationRequest,
    RagAnswerEvaluationResponse,
    RagEvaluationCase,
    RagEvaluationCaseResult,
    RagEvaluationRequest,
    RagEvaluationResponse,
    RagEvaluationSummary,
    RetrievalHit,
)

TOKEN_PATTERN = re.compile(r"[\u4e00-\u9fff]|[a-zA-Z0-9]+")
STOP_TOKENS = {
    "的",
    "了",
    "和",
    "与",
    "是",
    "在",
    "要",
    "为",
    "看",
    "什么",
    "哪些",
    "the",
    "and",
    "or",
    "to",
    "of",
    "in",
    "is",
    "are",
}
DEFAULT_JUDGE_MODEL = "gpt-4o-mini"


def evaluate_rag_cases(
    *,
    request: RagEvaluationRequest,
    project_id: str,
    db: Session,
) -> RagEvaluationResponse:
    """Run retrieval evaluation cases against one project knowledge base."""
    case_results = [
        _evaluate_case(
            case=case,
            project_id=project_id,
            db=db,
            retrieval_limit=request.retrieval_limit,
            min_recall_threshold=request.min_recall_threshold,
            min_context_relevance=request.min_context_relevance,
        )
        for case in request.cases
    ]
    return RagEvaluationResponse(
        project_id=project_id,
        retrieval_limit=request.retrieval_limit,
        summary=_summarize(case_results),
        cases=case_results,
    )


def evaluate_rag_answer(request: RagAnswerEvaluationRequest) -> RagAnswerEvaluationResponse:
    """Evaluate whether one generated answer is relevant and context-grounded."""
    answer_tokens = _content_tokens(request.answer)
    query_tokens = _content_tokens(request.query)
    context_text = "\n".join(request.contexts)
    context_tokens = set(_content_tokens(context_text))
    matched_expected_terms = _matched_terms_in_text(request.expected_terms, request.answer)
    context_expected_terms = _matched_terms_in_text(request.expected_terms, context_text)
    missing_expected_terms = [term for term in request.expected_terms if term not in matched_expected_terms]
    unsupported_expected_terms = [term for term in matched_expected_terms if term not in context_expected_terms]

    token_grounding = len(set(answer_tokens) & context_tokens) / max(len(set(answer_tokens)), 1)
    answer_relevance = len(set(query_tokens) & set(answer_tokens)) / max(len(set(query_tokens)), 1)
    expected_term_coverage = (
        len(matched_expected_terms) / len(request.expected_terms)
        if request.expected_terms
        else 1.0
    )
    grounded_expected_term_rate = (
        len([term for term in matched_expected_terms if term in context_expected_terms]) / len(matched_expected_terms)
        if matched_expected_terms
        else 0.0 if request.expected_terms else 1.0
    )
    faithfulness = (
        token_grounding * 0.6 + grounded_expected_term_rate * 0.4
        if request.expected_terms
        else token_grounding
    )
    llm_judge = _run_optional_llm_judge(request) if request.use_llm_judge else None
    passed = faithfulness >= request.min_faithfulness and answer_relevance >= request.min_answer_relevance

    return RagAnswerEvaluationResponse(
        query=request.query,
        metrics={
            "faithfulness": round(faithfulness, 4),
            "answer_relevance": round(answer_relevance, 4),
            "token_grounding": round(token_grounding, 4),
            "expected_term_coverage": round(expected_term_coverage, 4),
            "grounded_expected_term_rate": round(grounded_expected_term_rate, 4),
        },
        passed=passed,
        matched_expected_terms=matched_expected_terms,
        missing_expected_terms=missing_expected_terms,
        unsupported_expected_terms=unsupported_expected_terms,
        llm_judge=llm_judge,
        notes=_answer_notes(
            passed=passed,
            faithfulness=faithfulness,
            answer_relevance=answer_relevance,
            missing_expected_terms=missing_expected_terms,
            unsupported_expected_terms=unsupported_expected_terms,
            llm_judge=llm_judge,
        ),
    )


def _evaluate_case(
    *,
    case: RagEvaluationCase,
    project_id: str,
    db: Session,
    retrieval_limit: int,
    min_recall_threshold: float,
    min_context_relevance: float,
) -> RagEvaluationCaseResult:
    hits = retrieve_relevant_chunks(query=case.query, limit=retrieval_limit, project_id=project_id, db=db)
    retrieved_chunk_ids = [hit.chunk_id for hit in hits]
    expected_chunk_ids = set(case.expected_chunk_ids)
    matched_expected_chunk_ids = [chunk_id for chunk_id in retrieved_chunk_ids if chunk_id in expected_chunk_ids]
    missing_expected_chunk_ids = [chunk_id for chunk_id in case.expected_chunk_ids if chunk_id not in retrieved_chunk_ids]
    matched_expected_terms = _matched_terms(case.expected_terms, hits)

    relevant_ranks = _relevant_ranks(
        hits=hits,
        expected_chunk_ids=expected_chunk_ids,
        expected_terms=case.expected_terms,
    )
    expected_evidence_count = max(len(case.expected_chunk_ids) + len(case.expected_terms), 1)
    matched_evidence_count = len(matched_expected_chunk_ids) + len(matched_expected_terms)
    relevant_hit_count = len(relevant_ranks)
    recall_at_k = min(matched_evidence_count / expected_evidence_count, 1.0)
    precision_at_k = relevant_hit_count / max(len(hits), 1)
    mrr_at_k = 1 / relevant_ranks[0] if relevant_ranks else 0.0
    context_relevance = _context_relevance(case.query, hits)
    context_coverage = _context_coverage(case.expected_terms, hits)
    hit_rate = 1.0 if relevant_ranks else 0.0
    passed = recall_at_k >= min_recall_threshold and context_relevance >= min_context_relevance

    return RagEvaluationCaseResult(
        query=case.query,
        retrieved_chunk_ids=retrieved_chunk_ids,
        matched_expected_chunk_ids=matched_expected_chunk_ids,
        missing_expected_chunk_ids=missing_expected_chunk_ids,
        matched_expected_terms=matched_expected_terms,
        metrics={
            "hit_rate": round(hit_rate, 4),
            "precision_at_k": round(precision_at_k, 4),
            "recall_at_k": round(recall_at_k, 4),
            "mrr_at_k": round(mrr_at_k, 4),
            "context_relevance": round(context_relevance, 4),
            "context_coverage": round(context_coverage, 4),
        },
        passed=passed,
        notes=_case_notes(
            hits=hits,
            expected_chunk_ids=case.expected_chunk_ids,
            expected_terms=case.expected_terms,
            missing_expected_chunk_ids=missing_expected_chunk_ids,
            matched_expected_terms=matched_expected_terms,
        ),
    )


def _summarize(case_results: list[RagEvaluationCaseResult]) -> RagEvaluationSummary:
    metric_names = [
        "hit_rate",
        "precision_at_k",
        "recall_at_k",
        "mrr_at_k",
        "context_relevance",
        "context_coverage",
    ]
    averages = {
        metric: round(mean(result.metrics[metric] for result in case_results), 4)
        for metric in metric_names
    }
    passed_cases = sum(1 for result in case_results if result.passed)
    return RagEvaluationSummary(
        cases_count=len(case_results),
        passed_cases=passed_cases,
        pass_rate=round(passed_cases / max(len(case_results), 1), 4),
        average_hit_rate=averages["hit_rate"],
        average_precision_at_k=averages["precision_at_k"],
        average_recall_at_k=averages["recall_at_k"],
        average_mrr_at_k=averages["mrr_at_k"],
        average_context_relevance=averages["context_relevance"],
        average_context_coverage=averages["context_coverage"],
    )


def _relevant_ranks(
    *,
    hits: list[RetrievalHit],
    expected_chunk_ids: set[str],
    expected_terms: list[str],
) -> list[int]:
    ranks: list[int] = []
    for index, hit in enumerate(hits, start=1):
        if hit.chunk_id in expected_chunk_ids or _contains_any_term(hit.snippet, expected_terms):
            ranks.append(index)
    return ranks


def _matched_terms(expected_terms: list[str], hits: list[RetrievalHit]) -> list[str]:
    context = _combined_context(hits)
    return [term for term in expected_terms if term.strip() and term.strip().lower() in context]


def _context_relevance(query: str, hits: list[RetrievalHit]) -> float:
    query_tokens = set(_tokenize(query))
    if not query_tokens or not hits:
        return 0.0
    context_tokens = set(_tokenize(_combined_context(hits)))
    return len(query_tokens & context_tokens) / len(query_tokens)


def _context_coverage(expected_terms: list[str], hits: list[RetrievalHit]) -> float:
    if not expected_terms:
        return 1.0 if hits else 0.0
    return len(_matched_terms(expected_terms, hits)) / len(expected_terms)


def _contains_any_term(text: str, expected_terms: list[str]) -> bool:
    normalized_text = text.lower()
    return any(term.strip() and term.strip().lower() in normalized_text for term in expected_terms)


def _combined_context(hits: list[RetrievalHit]) -> str:
    return "\n".join(hit.snippet.lower() for hit in hits)


def _tokenize(text: str) -> list[str]:
    return [match.group(0).lower() for match in TOKEN_PATTERN.finditer(text)]


def _content_tokens(text: str) -> list[str]:
    return [token for token in _tokenize(text) if token not in STOP_TOKENS]


def _matched_terms_in_text(expected_terms: list[str], text: str) -> list[str]:
    normalized_text = text.lower()
    return [term for term in expected_terms if term.strip() and term.strip().lower() in normalized_text]


def _run_optional_llm_judge(request: RagAnswerEvaluationRequest) -> dict[str, object]:
    """Run an optional OpenAI-compatible LLM judge with graceful degradation."""
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return {
            "available": False,
            "error": "OPENAI_API_KEY is not configured",
        }

    try:
        from langchain_openai import ChatOpenAI

        kwargs = {
            "model": request.judge_model or os.getenv("RAG_JUDGE_MODEL", DEFAULT_JUDGE_MODEL),
            "temperature": 0,
            "api_key": api_key,
        }
        base_url = os.getenv("OPENAI_BASE_URL") or os.getenv("BASE_API_URL")
        if base_url:
            kwargs["base_url"] = base_url
        judge = ChatOpenAI(**kwargs)
        response = judge.invoke(_judge_prompt(request))
        content = str(getattr(response, "content", response))
        parsed = _parse_judge_json(content)
        parsed["available"] = True
        return parsed
    except Exception as exc:  # pragma: no cover - external provider failure path
        return {
            "available": False,
            "error": str(exc),
        }


def _judge_prompt(request: RagAnswerEvaluationRequest) -> str:
    """Build a compact JSON-only judge prompt."""
    contexts = "\n".join(f"- {context[:1000]}" for context in request.contexts[:5])
    return f"""你是一个严格的 RAG 评测员。请只输出 JSON，不要输出 Markdown。
评分范围是 0 到 1。

用户问题：
{request.query}

检索上下文：
{contexts}

待评测答案：
{request.answer}

期望术语：
{", ".join(request.expected_terms) if request.expected_terms else "无"}

请输出：
{{
  "faithfulness": 0.0,
  "answer_relevance": 0.0,
  "hallucination_risk": 0.0,
  "rationale": "一句中文理由"
}}
"""


def _parse_judge_json(content: str) -> dict[str, object]:
    """Parse a JSON object from a model response."""
    match = re.search(r"\{.*\}", content, flags=re.DOTALL)
    if not match:
        raise ValueError("Judge response did not contain a JSON object")
    parsed = json.loads(match.group(0))
    return {
        "faithfulness": float(parsed.get("faithfulness", 0.0)),
        "answer_relevance": float(parsed.get("answer_relevance", 0.0)),
        "hallucination_risk": float(parsed.get("hallucination_risk", 1.0)),
        "rationale": str(parsed.get("rationale", "")),
    }


def _answer_notes(
    *,
    passed: bool,
    faithfulness: float,
    answer_relevance: float,
    missing_expected_terms: list[str],
    unsupported_expected_terms: list[str],
    llm_judge: dict[str, object] | None,
) -> list[str]:
    notes: list[str] = []
    if passed:
        notes.append("答案和检索上下文的一致性达到当前阈值。")
    if faithfulness < 0.75:
        notes.append("答案中存在较多未被上下文支撑的内容，需要检查幻觉或证据缺失。")
    if answer_relevance < 0.2:
        notes.append("答案和用户问题的词面相关性偏低，需要检查 query rewrite 或回答是否跑题。")
    if missing_expected_terms:
        notes.append("答案缺少期望覆盖的关键术语。")
    if unsupported_expected_terms:
        notes.append("答案提到了期望术语，但检索上下文未支撑这些术语。")
    if llm_judge and not llm_judge.get("available"):
        notes.append("LLM-as-judge 未启用或不可用，当前结果来自确定性 baseline。")
    if llm_judge and llm_judge.get("available") and llm_judge.get("rationale"):
        notes.append(f"LLM judge: {llm_judge['rationale']}")
    return notes


def _case_notes(
    *,
    hits: list[RetrievalHit],
    expected_chunk_ids: list[str],
    expected_terms: list[str],
    missing_expected_chunk_ids: list[str],
    matched_expected_terms: list[str],
) -> list[str]:
    notes: list[str] = []
    if not hits:
        notes.append("未召回任何上下文，优先检查资料是否入库、project_id 是否正确、向量索引是否重建。")
    if expected_chunk_ids and missing_expected_chunk_ids:
        notes.append("存在未命中的黄金 chunk，说明召回或排序需要优化。")
    if expected_terms and len(matched_expected_terms) < len(expected_terms):
        notes.append("期望证据术语覆盖不完整，可能需要改进切块、query rewrite 或 rerank。")
    if not expected_chunk_ids and not expected_terms:
        notes.append("该 case 没有标注黄金 chunk 或期望术语，只能评估上下文相关性。")
    return notes
