from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from api.app import app
from api.database import SessionLocal
from api.jobs import mark_stale_running_ingestion_jobs_failed, process_ingestion_job
from api.models import IngestionJob, IngestionJobFile, KnowledgeChunk, KnowledgeDocument
from api.vector_index import load_project_vector_index

client = TestClient(app)


def _auth_headers() -> dict[str, str]:
    response = client.post(
        "/api/auth/register",
        json={
            "email": f"user-{uuid4().hex}@example.com",
            "password": "CorrectHorse123",
        },
    )
    assert response.status_code == 201
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_endpoint() -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_competitors_endpoint() -> None:
    response = client.get("/api/competitors")

    assert response.status_code == 200
    assert response.json()[0]["name"]


def test_data_sources_endpoint() -> None:
    response = client.get("/api/data-sources")

    assert response.status_code == 200
    payload = response.json()
    assert payload
    assert {item["integration_status"] for item in payload} >= {"active", "planned"}


def test_upload_endpoint_accepts_files() -> None:
    response = client.post(
        "/api/uploads",
        headers=_auth_headers(),
        files={"files": ("report.txt", b"hello automotive report", "text/plain")},
    )

    assert response.status_code == 200
    assert response.json()["files"][0]["filename"] == "report.txt"
    assert response.json()["files"][0]["status"] == "parsed"
    assert response.json()["files"][0]["chunks_count"] >= 1


def test_knowledge_chunks_endpoint_returns_recent_chunks() -> None:
    headers = _auth_headers()
    client.post(
        "/api/uploads",
        headers=headers,
        files={"files": ("chunk-demo.txt", b"hello automotive report", "text/plain")},
    )

    response = client.get("/api/knowledge/chunks", headers=headers)

    assert response.status_code == 200
    assert response.json()


def test_knowledge_search_endpoint_returns_relevant_chunks() -> None:
    headers = _auth_headers()
    client.post(
        "/api/uploads",
        headers=headers,
        files={
            "files": (
                "rag-demo.txt",
                "智能驾驶和补能效率是新能源 SUV 的核心竞品维度".encode(),
                "text/plain",
            )
        },
    )

    response = client.get("/api/knowledge/search", headers=headers, params={"query": "智能驾驶"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["hits"]
    assert payload["hits"][0]["filename"] == "rag-demo.txt"
    assert "智能驾驶" in payload["hits"][0]["snippet"]


def test_upload_persists_documents_and_chunks_to_database() -> None:
    headers = _auth_headers()
    project_response = client.get("/api/projects/current", headers=headers)
    assert project_response.status_code == 200
    project_id = project_response.json()["id"]

    response = client.post(
        "/api/uploads",
        headers=headers,
        files={
            "files": (
                "db-persist-demo.txt",
                "数据库持久化让知识库可以分页、审计和权限过滤".encode(),
                "text/plain",
            )
        },
    )

    assert response.status_code == 200
    with SessionLocal() as db:
        document = db.scalar(
            select(KnowledgeDocument).where(
                KnowledgeDocument.project_id == project_id,
                KnowledgeDocument.filename == "db-persist-demo.txt",
            )
        )
        assert document is not None
        chunk = db.scalar(select(KnowledgeChunk).where(KnowledgeChunk.document_id == document.id))
        assert chunk is not None
        assert chunk.project_id == project_id


def test_duplicate_upload_reuses_existing_document_chunks() -> None:
    headers = _auth_headers()
    project_response = client.get("/api/projects/current", headers=headers)
    assert project_response.status_code == 200
    project_id = project_response.json()["id"]
    content = "同一份竞品资料不应该重复进入知识库".encode()

    first_response = client.post(
        "/api/uploads",
        headers=headers,
        files={"files": ("dedupe-a.txt", content, "text/plain")},
    )
    second_response = client.post(
        "/api/uploads",
        headers=headers,
        files={"files": ("dedupe-b.txt", content, "text/plain")},
    )

    assert first_response.status_code == 200
    assert second_response.status_code == 200
    first_file = first_response.json()["files"][0]
    second_file = second_response.json()["files"][0]
    assert first_file["duplicate_of_document_id"] is None
    assert second_file["duplicate_of_document_id"]
    assert second_file["chunks_count"] == first_file["chunks_count"]

    with SessionLocal() as db:
        document_count = db.scalar(
            select(func.count()).select_from(KnowledgeDocument).where(KnowledgeDocument.project_id == project_id)
        )
        chunk_count = db.scalar(
            select(func.count()).select_from(KnowledgeChunk).where(KnowledgeChunk.project_id == project_id)
        )

    assert document_count == 1
    assert chunk_count == first_file["chunks_count"]
    vector_entries = load_project_vector_index(project_id)
    assert vector_entries is not None
    assert len(vector_entries) == first_file["chunks_count"]


def test_async_upload_creates_job_and_worker_processes_it(monkeypatch) -> None:
    enqueued_jobs: list[str] = []
    monkeypatch.setattr("api.jobs.enqueue_ingestion_job", enqueued_jobs.append)
    headers = _auth_headers()

    response = client.post(
        "/api/uploads/async",
        headers=headers,
        files={
            "files": (
                "async-rag-demo.txt",
                "异步队列会让大文件解析不阻塞 HTTP 请求".encode(),
                "text/plain",
            )
        },
    )

    assert response.status_code == 202
    payload = response.json()
    assert payload["job_id"]
    assert payload["files"][0]["status"] == "accepted"
    assert enqueued_jobs == [payload["job_id"]]

    status_response = client.get(f"/api/ingestion-jobs/{payload['job_id']}", headers=headers)
    assert status_response.status_code == 200
    assert status_response.json()["status"] == "queued"
    assert status_response.json()["file_details"][0]["filename"] == "async-rag-demo.txt"
    assert status_response.json()["file_details"][0]["status"] == "queued"
    list_response = client.get("/api/ingestion-jobs", headers=headers)
    assert list_response.status_code == 200
    assert list_response.json()[0]["id"] == payload["job_id"]
    assert list_response.json()[0]["filenames"] == ["async-rag-demo.txt"]
    assert list_response.json()[0]["file_details"][0]["filename"] == "async-rag-demo.txt"
    events_response = client.get(f"/api/ingestion-jobs/{payload['job_id']}/events", headers=headers)
    assert events_response.status_code == 200
    assert [event["event_type"] for event in events_response.json()] == ["job_created", "job_enqueued"]

    with SessionLocal() as db:
        process_ingestion_job(payload["job_id"], db)

    completed_response = client.get(f"/api/ingestion-jobs/{payload['job_id']}", headers=headers)
    assert completed_response.status_code == 200
    assert completed_response.json()["status"] == "completed"
    completed_events_response = client.get(f"/api/ingestion-jobs/{payload['job_id']}/events", headers=headers)
    assert completed_events_response.status_code == 200
    completed_event_types = [event["event_type"] for event in completed_events_response.json()]
    assert completed_event_types[-3:] == ["file_started", "file_parsed", "job_completed"]

    search_response = client.get(
        "/api/knowledge/search",
        headers=headers,
        params={"query": "异步队列"},
    )
    assert search_response.status_code == 200
    assert search_response.json()["hits"]


def test_failed_ingestion_file_can_be_retried(monkeypatch) -> None:
    enqueued_jobs: list[str] = []
    monkeypatch.setattr("api.jobs.enqueue_ingestion_job", enqueued_jobs.append)
    headers = _auth_headers()

    response = client.post(
        "/api/uploads/async",
        headers=headers,
        files={"files": ("retry-demo.txt", b"retry failed file", "text/plain")},
    )

    assert response.status_code == 202
    job_id = response.json()["job_id"]

    with SessionLocal() as db:
        job = db.get(IngestionJob, job_id)
        assert job is not None
        job_file = db.scalar(select(IngestionJobFile).where(IngestionJobFile.job_id == job_id))
        assert job_file is not None
        job.status = "failed"
        job.error_message = "parser exploded"
        job_file.status = "failed"
        job_file.error_message = "parser exploded"
        db.commit()

    retry_response = client.post(f"/api/ingestion-jobs/{job_id}/retry-failed", headers=headers)

    assert retry_response.status_code == 200
    payload = retry_response.json()
    assert payload["status"] == "queued"
    assert payload["processed_files"] == 0
    assert payload["error_message"] is None
    assert payload["file_details"][0]["status"] == "queued"
    assert payload["file_details"][0]["error_message"] is None
    assert enqueued_jobs == [job_id, job_id]
    events_response = client.get(f"/api/ingestion-jobs/{job_id}/events", headers=headers)
    assert events_response.status_code == 200
    assert events_response.json()[-1]["event_type"] == "job_retried"


def test_retry_ingestion_job_without_failed_files_returns_400(monkeypatch) -> None:
    enqueued_jobs: list[str] = []
    monkeypatch.setattr("api.jobs.enqueue_ingestion_job", enqueued_jobs.append)
    headers = _auth_headers()

    response = client.post(
        "/api/uploads/async",
        headers=headers,
        files={"files": ("no-retry-demo.txt", b"queued file", "text/plain")},
    )

    assert response.status_code == 202
    retry_response = client.post(f"/api/ingestion-jobs/{response.json()['job_id']}/retry-failed", headers=headers)

    assert retry_response.status_code == 400
    assert enqueued_jobs == [response.json()["job_id"]]


def test_stale_running_ingestion_job_is_marked_failed(monkeypatch) -> None:
    enqueued_jobs: list[str] = []
    monkeypatch.setattr("api.jobs.enqueue_ingestion_job", enqueued_jobs.append)
    headers = _auth_headers()

    response = client.post(
        "/api/uploads/async",
        headers=headers,
        files={"files": ("stale-running-demo.txt", b"stale running file", "text/plain")},
    )

    assert response.status_code == 202
    job_id = response.json()["job_id"]

    with SessionLocal() as db:
        job = db.get(IngestionJob, job_id)
        assert job is not None
        job_file = db.scalar(select(IngestionJobFile).where(IngestionJobFile.job_id == job_id))
        assert job_file is not None
        job.status = "running"
        job.started_at = datetime.now(UTC) - timedelta(hours=2)
        job_file.status = "running"
        db.commit()

        marked_count = mark_stale_running_ingestion_jobs_failed(db=db, stale_after_seconds=3600)
        db.refresh(job)
        db.refresh(job_file)

        assert marked_count == 1
        assert job.status == "failed"
        assert job_file.status == "failed"
        assert job.error_message
        assert job_file.error_message == job.error_message

    events_response = client.get(f"/api/ingestion-jobs/{job_id}/events", headers=headers)
    assert events_response.status_code == 200
    assert [event["event_type"] for event in events_response.json()][-2:] == ["file_timeout", "job_timeout"]


def test_ingestion_job_list_is_scoped_to_current_user_project(monkeypatch) -> None:
    enqueued_jobs: list[str] = []
    monkeypatch.setattr("api.jobs.enqueue_ingestion_job", enqueued_jobs.append)
    owner_headers = _auth_headers()
    other_headers = _auth_headers()

    response = client.post(
        "/api/uploads/async",
        headers=owner_headers,
        files={"files": ("private-job.txt", b"private queued job", "text/plain")},
    )

    assert response.status_code == 202
    owner_jobs = client.get("/api/ingestion-jobs", headers=owner_headers)
    other_jobs = client.get("/api/ingestion-jobs", headers=other_headers)

    assert owner_jobs.status_code == 200
    assert other_jobs.status_code == 200
    assert owner_jobs.json()[0]["id"] == response.json()["job_id"]
    assert all(job["id"] != response.json()["job_id"] for job in other_jobs.json())


def test_analyze_endpoint_uses_mock_by_default() -> None:
    response = client.post(
        "/api/analyze",
        headers=_auth_headers(),
        json={"query": "分析新能源中型 SUV 竞品"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "mocked"


def test_analyze_endpoint_returns_retrieval_evidence() -> None:
    headers = _auth_headers()
    client.post(
        "/api/uploads",
        headers=headers,
        files={
            "files": (
                "analysis-evidence.txt",
                "家庭座舱体验和智能驾驶体验影响用户购买决策".encode(),
                "text/plain",
            )
        },
    )

    response = client.post(
        "/api/analyze",
        headers=headers,
        json={"query": "智能驾驶体验"},
    )

    assert response.status_code == 200
    assert response.json()["evidence"]


def test_knowledge_search_is_scoped_to_current_user_project() -> None:
    owner_headers = _auth_headers()
    other_headers = _auth_headers()
    marker = f"隔离证据-{uuid4().hex}"

    client.post(
        "/api/uploads",
        headers=owner_headers,
        files={
            "files": (
                "private-evidence.txt",
                f"{marker} 只属于第一个用户的项目".encode(),
                "text/plain",
            )
        },
    )

    owner_response = client.get(
        "/api/knowledge/search",
        headers=owner_headers,
        params={"query": marker},
    )
    other_response = client.get(
        "/api/knowledge/search",
        headers=other_headers,
        params={"query": marker},
    )

    assert owner_response.status_code == 200
    assert other_response.status_code == 200
    assert owner_response.json()["hits"]
    assert other_response.json()["hits"] == []
