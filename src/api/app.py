"""FastAPI app exposing the automotive insights backend."""

from typing import Annotated

from fastapi import Depends, FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from api.auth import (
    get_current_user,
    get_optional_current_user,
    get_user_project,
)
from api.auth import (
    router as auth_router,
)
from api.database import create_app_tables, get_db
from api.ingestion import ingest_upload_file, list_recent_chunks
from api.jobs import (
    create_ingestion_job,
    get_ingestion_job_for_project,
    list_ingestion_job_events_for_project,
    list_ingestion_jobs_for_project,
    public_job,
    retry_failed_ingestion_job,
)
from api.models import User
from api.rag_evaluation import evaluate_rag_answer, evaluate_rag_cases
from api.retrieval import retrieve_relevant_chunks
from api.schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    Competitor,
    DataSource,
    DocumentChunk,
    HealthResponse,
    IngestionJobEventPublic,
    IngestionJobPublic,
    KnowledgeSearchResponse,
    ProjectSummary,
    RagAnswerEvaluationRequest,
    RagAnswerEvaluationResponse,
    RagEvaluationRequest,
    RagEvaluationResponse,
    UploadResponse,
    WorkflowNode,
)
from api.services import (
    get_project_summary,
    get_project_summary_for_model,
    list_competitors,
    list_data_sources,
    list_workflow_nodes,
    run_analysis,
)

APP_VERSION = "0.1.0"


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="AI Automotive Insights API",
        version=APP_VERSION,
        description="HTTP wrapper for the LangGraph automotive competitor analysis workflow.",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://127.0.0.1:5173",
            "http://localhost:5173",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    create_app_tables()
    app.include_router(auth_router)

    @app.get("/api/health", response_model=HealthResponse)
    async def health() -> HealthResponse:
        """Return service health without touching paid external dependencies."""
        return HealthResponse(status="ok", service="automotive-insights-api", version=APP_VERSION)

    @app.get("/api/projects/current", response_model=ProjectSummary)
    async def current_project(
        user: Annotated[User | None, Depends(get_optional_current_user)],
        db: Annotated[Session, Depends(get_db)],
    ) -> ProjectSummary:
        """Return the active analysis project."""
        if user is not None:
            project = get_user_project(user=user, db=db)
            return get_project_summary_for_model(project)
        return get_project_summary()

    @app.get("/api/competitors", response_model=list[Competitor])
    async def competitors() -> list[Competitor]:
        """Return structured competitor rows."""
        return list_competitors()

    @app.get("/api/workflow/nodes", response_model=list[WorkflowNode])
    async def workflow_nodes() -> list[WorkflowNode]:
        """Return public workflow node states."""
        return list_workflow_nodes()

    @app.get("/api/data-sources", response_model=list[DataSource])
    async def data_sources() -> list[DataSource]:
        """Return available and planned RAG data sources."""
        return list_data_sources()

    @app.post("/api/uploads", response_model=UploadResponse)
    async def upload_files(
        user: Annotated[User, Depends(get_current_user)],
        db: Annotated[Session, Depends(get_db)],
        project_id: str | None = Query(default=None),
        files: list[UploadFile] = File(...),
    ) -> UploadResponse:
        """Accept uploaded files and run the local ingestion pipeline."""
        project = get_user_project(user=user, db=db, project_id=project_id)
        try:
            summaries = [await ingest_upload_file(file, project_id=project.id, db=db) for file in files]
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return UploadResponse(files=summaries, next_step="embed_and_index")

    @app.post("/api/uploads/async", response_model=UploadResponse, status_code=202)
    async def upload_files_async(
        user: Annotated[User, Depends(get_current_user)],
        db: Annotated[Session, Depends(get_db)],
        project_id: str | None = Query(default=None),
        files: list[UploadFile] = File(...),
    ) -> UploadResponse:
        """Store uploaded files and enqueue parsing work in Redis."""
        project = get_user_project(user=user, db=db, project_id=project_id)
        try:
            job, summaries = await create_ingestion_job(files=files, project_id=project.id, db=db)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        return UploadResponse(files=summaries, next_step="queued_for_worker", job_id=job.id)

    @app.get("/api/ingestion-jobs/{job_id}", response_model=IngestionJobPublic)
    async def ingestion_job_status(
        job_id: str,
        user: Annotated[User, Depends(get_current_user)],
        db: Annotated[Session, Depends(get_db)],
        project_id: str | None = Query(default=None),
    ) -> IngestionJobPublic:
        """Return a background ingestion job owned by the current user project."""
        project = get_user_project(user=user, db=db, project_id=project_id)
        job = get_ingestion_job_for_project(job_id=job_id, project_id=project.id, db=db)
        if job is None:
            raise HTTPException(status_code=404, detail="Ingestion job not found")
        return public_job(job)

    @app.post("/api/ingestion-jobs/{job_id}/retry-failed", response_model=IngestionJobPublic)
    async def retry_failed_ingestion_files(
        job_id: str,
        user: Annotated[User, Depends(get_current_user)],
        db: Annotated[Session, Depends(get_db)],
        project_id: str | None = Query(default=None),
    ) -> IngestionJobPublic:
        """Requeue failed files for a background ingestion job."""
        project = get_user_project(user=user, db=db, project_id=project_id)
        job = get_ingestion_job_for_project(job_id=job_id, project_id=project.id, db=db)
        if job is None:
            raise HTTPException(status_code=404, detail="Ingestion job not found")
        if not any(job_file.status == "failed" for job_file in job.files):
            raise HTTPException(status_code=400, detail="No failed files to retry")
        try:
            retried_job = retry_failed_ingestion_job(job_id=job_id, project_id=project.id, db=db)
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        if retried_job is None:
            raise HTTPException(status_code=404, detail="Ingestion job not found")
        return public_job(retried_job)

    @app.get("/api/ingestion-jobs/{job_id}/events", response_model=list[IngestionJobEventPublic])
    async def ingestion_job_events(
        job_id: str,
        user: Annotated[User, Depends(get_current_user)],
        db: Annotated[Session, Depends(get_db)],
        project_id: str | None = Query(default=None),
        limit: int = Query(default=50, ge=1, le=100),
    ) -> list[IngestionJobEventPublic]:
        """Return lifecycle events for a project-owned ingestion job."""
        project = get_user_project(user=user, db=db, project_id=project_id)
        events = list_ingestion_job_events_for_project(
            job_id=job_id,
            project_id=project.id,
            db=db,
            limit=limit,
        )
        if events is None:
            raise HTTPException(status_code=404, detail="Ingestion job not found")
        return events

    @app.get("/api/ingestion-jobs", response_model=list[IngestionJobPublic])
    async def ingestion_jobs(
        user: Annotated[User, Depends(get_current_user)],
        db: Annotated[Session, Depends(get_db)],
        project_id: str | None = Query(default=None),
        limit: int = Query(default=20, ge=1, le=50),
    ) -> list[IngestionJobPublic]:
        """Return recent background ingestion jobs for the current project."""
        project = get_user_project(user=user, db=db, project_id=project_id)
        return list_ingestion_jobs_for_project(project_id=project.id, db=db, limit=limit)

    @app.get("/api/knowledge/chunks", response_model=list[DocumentChunk])
    async def knowledge_chunks(
        user: Annotated[User, Depends(get_current_user)],
        db: Annotated[Session, Depends(get_db)],
        project_id: str | None = Query(default=None),
        limit: int = Query(default=20, ge=1, le=100),
    ) -> list[DocumentChunk]:
        """Return recent parsed chunks for debugging and demos."""
        project = get_user_project(user=user, db=db, project_id=project_id)
        return list_recent_chunks(limit=limit, project_id=project.id, db=db)

    @app.get("/api/knowledge/search", response_model=KnowledgeSearchResponse)
    async def knowledge_search(
        user: Annotated[User, Depends(get_current_user)],
        db: Annotated[Session, Depends(get_db)],
        query: str = Query(min_length=2, max_length=500),
        limit: int = Query(default=5, ge=1, le=20),
        project_id: str | None = Query(default=None),
    ) -> KnowledgeSearchResponse:
        """Search local knowledge chunks for RAG evidence."""
        project = get_user_project(user=user, db=db, project_id=project_id)
        return KnowledgeSearchResponse(
            query=query,
            hits=retrieve_relevant_chunks(query=query, limit=limit, project_id=project.id, db=db),
        )

    @app.post("/api/evaluations/rag", response_model=RagEvaluationResponse)
    async def evaluate_rag(
        request: RagEvaluationRequest,
        user: Annotated[User, Depends(get_current_user)],
        db: Annotated[Session, Depends(get_db)],
    ) -> RagEvaluationResponse:
        """Run deterministic retrieval evaluation for the current project."""
        project = get_user_project(user=user, db=db, project_id=request.project_id)
        return evaluate_rag_cases(request=request, project_id=project.id, db=db)

    @app.post("/api/evaluations/rag/answer", response_model=RagAnswerEvaluationResponse)
    async def evaluate_rag_answer_endpoint(
        request: RagAnswerEvaluationRequest,
        _: Annotated[User, Depends(get_current_user)],
    ) -> RagAnswerEvaluationResponse:
        """Run deterministic answer-level RAG evaluation."""
        return evaluate_rag_answer(request)

    @app.post("/api/analyze", response_model=AnalyzeResponse)
    async def analyze(
        request: AnalyzeRequest,
        user: Annotated[User, Depends(get_current_user)],
        db: Annotated[Session, Depends(get_db)],
    ) -> AnalyzeResponse:
        """Run or simulate a LangGraph competitor analysis."""
        project = get_user_project(user=user, db=db, project_id=request.project_id)
        return await run_analysis(request, project_id=project.id, db=db)

    return app


app = create_app()
