"""Run RAG evaluation cases against a live FastAPI backend.

This script is designed for local regression checks and CI. It reads a golden
case file, authenticates against the API, runs /api/evaluations/rag, prints a
compact report, and exits non-zero when the pass-rate gate fails.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any
from urllib import error, request

DEFAULT_BASE_URL = "http://127.0.0.1:8000"
DEFAULT_CASES_FILE = Path("evals/rag/automotive_competitor_cases.jsonl")


def load_cases(path: Path) -> list[dict[str, Any]]:
    """Load RAG golden cases from JSON or JSONL."""
    if not path.exists():
        raise FileNotFoundError(f"Cases file not found: {path}")

    if path.suffix.lower() == ".jsonl":
        cases: list[dict[str, Any]] = []
        for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            try:
                cases.append(json.loads(stripped))
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSONL at line {line_number}: {exc}") from exc
        return cases

    payload = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict) and isinstance(payload.get("cases"), list):
        return payload["cases"]
    raise ValueError("JSON cases file must be a list or an object with a 'cases' list")


def request_json(
    *,
    base_url: str,
    path: str,
    method: str = "GET",
    token: str | None = None,
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Send a JSON request to the backend and parse the JSON response."""
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Accept": "application/json"}
    if payload is not None:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"

    req = request.Request(
        f"{base_url.rstrip('/')}{path}",
        data=data,
        headers=headers,
        method=method,
    )
    try:
        with request.urlopen(req, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code} from {path}: {body}") from exc
    except error.URLError as exc:
        raise RuntimeError(f"Cannot connect to {base_url}: {exc.reason}") from exc


def login(*, base_url: str, email: str, password: str) -> str:
    """Login and return an access token."""
    payload = request_json(
        base_url=base_url,
        path="/api/auth/login",
        method="POST",
        payload={"email": email, "password": password},
    )
    token = payload.get("access_token")
    if not isinstance(token, str) or not token:
        raise RuntimeError("Login response did not include an access_token")
    return token


def build_evaluation_payload(args: argparse.Namespace, cases: list[dict[str, Any]]) -> dict[str, Any]:
    """Build the API request body from CLI args and case file content."""
    payload: dict[str, Any] = {
        "cases": cases,
        "retrieval_limit": args.retrieval_limit,
        "min_recall_threshold": args.min_recall_threshold,
        "min_context_relevance": args.min_context_relevance,
    }
    if args.project_id:
        payload["project_id"] = args.project_id
    return payload


def print_report(result: dict[str, Any]) -> None:
    """Print a compact human-readable evaluation report."""
    summary = result["summary"]
    lines = [
        "RAG evaluation summary",
        f"- project_id: {result['project_id']}",
        f"- cases: {summary['passed_cases']}/{summary['cases_count']}",
        f"- pass_rate: {summary['pass_rate']:.2%}",
        f"- hit_rate: {summary['average_hit_rate']:.2%}",
        f"- precision@k: {summary['average_precision_at_k']:.2%}",
        f"- recall@k: {summary['average_recall_at_k']:.2%}",
        f"- mrr@k: {summary['average_mrr_at_k']:.2%}",
        f"- context_relevance: {summary['average_context_relevance']:.2%}",
        f"- context_coverage: {summary['average_context_coverage']:.2%}",
    ]

    failed_cases = [case for case in result["cases"] if not case["passed"]]
    if failed_cases:
        lines.extend(["", "Failed cases"])
        for case in failed_cases:
            lines.append(f"- {case['query']}")
            if case["notes"]:
                lines.append(f"  note: {case['notes'][0]}")
    sys.stdout.write("\n".join(lines) + "\n")


def parse_args(argv: list[str]) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description="Run RAG golden-set evaluation against the FastAPI backend.")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    parser.add_argument("--cases-file", type=Path, default=DEFAULT_CASES_FILE)
    parser.add_argument("--token", default="")
    parser.add_argument("--email", default="")
    parser.add_argument("--password", default="")
    parser.add_argument("--project-id", default="")
    parser.add_argument("--retrieval-limit", type=int, default=5)
    parser.add_argument("--min-recall-threshold", type=float, default=0.8)
    parser.add_argument("--min-context-relevance", type=float, default=0.2)
    parser.add_argument("--min-pass-rate", type=float, default=0.8)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Run the command and return a process exit code."""
    args = parse_args(argv or sys.argv[1:])
    cases = load_cases(args.cases_file)
    if not cases:
        raise RuntimeError("Cases file did not contain any evaluation case")

    token = args.token
    if not token:
        if not args.email or not args.password:
            raise RuntimeError("Provide --token or both --email and --password")
        token = login(base_url=args.base_url, email=args.email, password=args.password)

    result = request_json(
        base_url=args.base_url,
        path="/api/evaluations/rag",
        method="POST",
        token=token,
        payload=build_evaluation_payload(args, cases),
    )
    print_report(result)
    return 0 if result["summary"]["pass_rate"] >= args.min_pass_rate else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        sys.stderr.write(f"RAG evaluation failed: {exc}\n")
        raise SystemExit(2)
