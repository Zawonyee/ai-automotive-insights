import importlib.util
from pathlib import Path
from types import ModuleType


def _load_runner() -> ModuleType:
    script_path = Path(__file__).resolve().parents[2] / "scripts" / "run_rag_evaluation.py"
    spec = importlib.util.spec_from_file_location("run_rag_evaluation", script_path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_load_cases_reads_jsonl(tmp_path: Path) -> None:
    runner = _load_runner()
    cases_file = tmp_path / "cases.jsonl"
    cases_file.write_text(
        "\n".join(
            [
                "# comment",
                '{"query":"智能驾驶","expected_terms":["NOA"],"expected_chunk_ids":[]}',
                '{"query":"补能效率","expected_terms":["800V"],"expected_chunk_ids":[]}',
            ]
        ),
        encoding="utf-8",
    )

    cases = runner.load_cases(cases_file)

    assert [case["query"] for case in cases] == ["智能驾驶", "补能效率"]


def test_build_evaluation_payload_includes_thresholds() -> None:
    runner = _load_runner()
    args = runner.parse_args(
        [
            "--token",
            "test-token",
            "--project-id",
            "project-1",
            "--retrieval-limit",
            "8",
            "--min-recall-threshold",
            "0.7",
            "--min-context-relevance",
            "0.3",
        ]
    )

    payload = runner.build_evaluation_payload(args, [{"query": "智能驾驶", "expected_terms": ["NOA"]}])

    assert payload["project_id"] == "project-1"
    assert payload["retrieval_limit"] == 8
    assert payload["min_recall_threshold"] == 0.7
    assert payload["min_context_relevance"] == 0.3
    assert payload["cases"][0]["query"] == "智能驾驶"


def test_main_returns_nonzero_when_pass_rate_below_gate(monkeypatch, tmp_path: Path) -> None:
    runner = _load_runner()
    cases_file = tmp_path / "cases.jsonl"
    cases_file.write_text('{"query":"智能驾驶","expected_terms":["NOA"]}', encoding="utf-8")

    def fake_request_json(**kwargs):
        if kwargs["path"] == "/api/evaluations/rag":
            return {
                "project_id": "project-1",
                "retrieval_limit": 5,
                "summary": {
                    "cases_count": 1,
                    "passed_cases": 0,
                    "pass_rate": 0.0,
                    "average_hit_rate": 0.0,
                    "average_precision_at_k": 0.0,
                    "average_recall_at_k": 0.0,
                    "average_mrr_at_k": 0.0,
                    "average_context_relevance": 0.0,
                    "average_context_coverage": 0.0,
                },
                "cases": [
                    {
                        "query": "智能驾驶",
                        "passed": False,
                        "notes": ["未召回任何上下文"],
                    }
                ],
            }
        raise AssertionError("Unexpected request")

    monkeypatch.setattr(runner, "request_json", fake_request_json)

    exit_code = runner.main(
        [
            "--token",
            "test-token",
            "--cases-file",
            str(cases_file),
            "--min-pass-rate",
            "0.8",
        ]
    )

    assert exit_code == 1
