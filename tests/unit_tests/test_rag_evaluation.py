from uuid import uuid4

from fastapi.testclient import TestClient

from api.app import app

client = TestClient(app)


def _auth_headers() -> dict[str, str]:
    response = client.post(
        "/api/auth/register",
        json={
            "email": f"rag-eval-{uuid4().hex}@example.com",
            "password": "CorrectHorse123",
        },
    )
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_rag_evaluation_scores_golden_case() -> None:
    headers = _auth_headers()
    upload_response = client.post(
        "/api/uploads",
        headers=headers,
        files={
            "files": (
                "rag-eval-demo.txt",
                "智能驾驶能力和补能效率是新能源 SUV 竞品分析中的核心证据。".encode(),
                "text/plain",
            )
        },
    )
    assert upload_response.status_code == 200

    evaluation_response = client.post(
        "/api/evaluations/rag",
        headers=headers,
        json={
            "retrieval_limit": 5,
            "cases": [
                {
                    "query": "新能源 SUV 竞品分析看什么",
                    "expected_terms": ["智能驾驶", "补能效率"],
                }
            ],
        },
    )

    assert evaluation_response.status_code == 200
    payload = evaluation_response.json()
    assert payload["summary"]["cases_count"] == 1
    assert payload["summary"]["passed_cases"] == 1
    assert payload["cases"][0]["matched_expected_terms"] == ["智能驾驶", "补能效率"]
    assert payload["cases"][0]["metrics"]["recall_at_k"] == 1.0
    assert payload["cases"][0]["metrics"]["mrr_at_k"] == 1.0


def test_rag_evaluation_reports_failed_case_diagnostics() -> None:
    headers = _auth_headers()
    evaluation_response = client.post(
        "/api/evaluations/rag",
        headers=headers,
        json={
            "cases": [
                {
                    "query": "不存在的召回问题",
                    "expected_terms": ["不存在的黄金证据"],
                }
            ],
        },
    )

    assert evaluation_response.status_code == 200
    payload = evaluation_response.json()
    assert payload["summary"]["passed_cases"] == 0
    assert payload["cases"][0]["passed"] is False
    assert payload["cases"][0]["notes"]


def test_rag_evaluation_requires_authentication() -> None:
    response = client.post(
        "/api/evaluations/rag",
        json={"cases": [{"query": "智能驾驶", "expected_terms": ["智能驾驶"]}]},
    )

    assert response.status_code == 401


def test_rag_answer_evaluation_scores_grounded_answer() -> None:
    headers = _auth_headers()

    response = client.post(
        "/api/evaluations/rag/answer",
        headers=headers,
        json={
            "query": "新能源 SUV 竞品分析看什么",
            "answer": "新能源 SUV 竞品分析应该重点关注智能驾驶和补能效率。",
            "contexts": ["智能驾驶能力和补能效率是新能源 SUV 竞品分析中的核心证据。"],
            "expected_terms": ["智能驾驶", "补能效率"],
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["passed"] is True
    assert payload["metrics"]["faithfulness"] >= 0.75
    assert payload["metrics"]["expected_term_coverage"] == 1.0
    assert payload["unsupported_expected_terms"] == []


def test_rag_answer_evaluation_flags_unsupported_answer_terms() -> None:
    headers = _auth_headers()

    response = client.post(
        "/api/evaluations/rag/answer",
        headers=headers,
        json={
            "query": "新能源 SUV 有什么差异化卖点",
            "answer": "这款车的差异化卖点是飞行模式和城市 NOA。",
            "contexts": ["资料只提到城市 NOA 和座舱体验，未提供其他差异化能力证据。"],
            "expected_terms": ["飞行模式", "城市 NOA"],
            "min_faithfulness": 0.9,
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["passed"] is False
    assert "飞行模式" in payload["unsupported_expected_terms"]
    assert payload["notes"]


def test_rag_answer_evaluation_degrades_when_llm_judge_has_no_key(monkeypatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    headers = _auth_headers()

    response = client.post(
        "/api/evaluations/rag/answer",
        headers=headers,
        json={
            "query": "新能源 SUV 竞品分析看什么",
            "answer": "新能源 SUV 竞品分析应该关注智能驾驶。",
            "contexts": ["智能驾驶是新能源 SUV 竞品分析中的核心证据。"],
            "expected_terms": ["智能驾驶"],
            "use_llm_judge": True,
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["llm_judge"]["available"] is False
    assert "OPENAI_API_KEY" in payload["llm_judge"]["error"]
