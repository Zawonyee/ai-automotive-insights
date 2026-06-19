"""Pydantic schemas for the public HTTP API.

这些模型是前后端契约，不应该直接复用 LangGraph 内部 state。
内部 state 服务于工作流，API schema 服务于外部调用者，两者职责不同。
"""

from typing import Any, Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Health check response returned by the API service."""

    status: Literal["ok"]
    service: str
    version: str


class UserRegisterRequest(BaseModel):
    """Request body for creating a user account."""

    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=8, max_length=128)
    display_name: str | None = Field(default=None, max_length=120)


class UserLoginRequest(BaseModel):
    """Request body for logging in with email and password."""

    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=8, max_length=128)


class UserPublic(BaseModel):
    """Safe user fields returned to the frontend."""

    id: str
    email: str
    display_name: str | None = None
    status: str


class TokenResponse(BaseModel):
    """Bearer token response for API authentication."""

    access_token: str
    token_type: Literal["bearer"] = "bearer"
    user: UserPublic


class ProjectSummary(BaseModel):
    """Current demo project shown in the frontend workspace."""

    id: str
    name: str
    description: str
    updated_at: str
    ingestion_progress: int = Field(ge=0, le=100)


class UploadSummary(BaseModel):
    """Metadata returned after the server accepts uploaded files."""

    filename: str
    content_type: str
    size_bytes: int
    status: Literal["accepted", "parsed", "unsupported"]
    parser: str | None = None
    text_chars: int = 0
    chunks_count: int = 0
    stored_path: str | None = None
    duplicate_of_document_id: str | None = None


class UploadResponse(BaseModel):
    """Response for a batch upload request."""

    files: list[UploadSummary]
    next_step: str
    job_id: str | None = None


class IngestionJobFilePublic(BaseModel):
    """Public status for one file inside an ingestion job."""

    id: str
    filename: str
    content_type: str
    size_bytes: int
    status: str
    error_message: str | None = None
    created_at: str


class IngestionJobEventPublic(BaseModel):
    """Public event emitted during one ingestion job lifecycle."""

    id: str
    job_id: str
    event_type: str
    level: str
    message: str
    filename: str | None = None
    created_at: str


class IngestionJobPublic(BaseModel):
    """Public background ingestion job status."""

    id: str
    project_id: str
    status: str
    total_files: int
    processed_files: int
    filenames: list[str] = []
    error_message: str | None = None
    created_at: str
    started_at: str | None = None
    finished_at: str | None = None
    file_details: list[IngestionJobFilePublic] = []


class DocumentChunk(BaseModel):
    """A parsed text chunk stored before embedding."""

    id: str
    document_id: str
    project_id: str | None = None
    filename: str
    chunk_index: int
    text: str
    parser: str
    source_path: str
    created_at: str


class DataSource(BaseModel):
    """External or private source that can feed the RAG workflow."""

    id: str
    name: str
    category: Literal[
        "private_documents",
        "vehicle_catalog",
        "official_public_data",
        "brand_owned_media",
        "market_research",
        "user_voice",
        "web_search",
    ]
    access_method: str
    rag_role: str
    freshness: str
    reliability: int = Field(ge=0, le=100)
    integration_status: Literal["active", "planned", "manual"]
    risk_note: str
    source_url: str | None = None


class RetrievalHit(BaseModel):
    """One local knowledge chunk recalled for a query."""

    chunk_id: str
    document_id: str
    project_id: str | None = None
    filename: str
    chunk_index: int
    score: float
    snippet: str
    citation_label: str | None = None
    citation: str | None = None


class KnowledgeSearchResponse(BaseModel):
    """Response for local knowledge-base retrieval."""

    query: str
    hits: list[RetrievalHit]


class RagEvaluationCase(BaseModel):
    """One golden case for retrieval evaluation."""

    query: str = Field(min_length=2, max_length=500)
    expected_chunk_ids: list[str] = Field(default_factory=list, max_length=20)
    expected_terms: list[str] = Field(default_factory=list, max_length=20)


class RagEvaluationRequest(BaseModel):
    """Batch request for project-level RAG evaluation."""

    cases: list[RagEvaluationCase] = Field(min_length=1, max_length=50)
    project_id: str | None = None
    retrieval_limit: int = Field(default=5, ge=1, le=20)
    min_recall_threshold: float = Field(default=0.8, ge=0.0, le=1.0)
    min_context_relevance: float = Field(default=0.2, ge=0.0, le=1.0)


class RagEvaluationCaseResult(BaseModel):
    """Metrics and diagnostics for one RAG evaluation case."""

    query: str
    retrieved_chunk_ids: list[str]
    matched_expected_chunk_ids: list[str]
    missing_expected_chunk_ids: list[str]
    matched_expected_terms: list[str]
    metrics: dict[str, float]
    passed: bool
    notes: list[str] = Field(default_factory=list)


class RagEvaluationSummary(BaseModel):
    """Aggregated RAG evaluation metrics."""

    cases_count: int
    passed_cases: int
    pass_rate: float
    average_hit_rate: float
    average_precision_at_k: float
    average_recall_at_k: float
    average_mrr_at_k: float
    average_context_relevance: float
    average_context_coverage: float


class RagEvaluationResponse(BaseModel):
    """Project-level RAG evaluation response."""

    project_id: str
    retrieval_limit: int
    summary: RagEvaluationSummary
    cases: list[RagEvaluationCaseResult]


class RagAnswerEvaluationRequest(BaseModel):
    """Request body for deterministic answer-level RAG evaluation."""

    query: str = Field(min_length=2, max_length=500)
    answer: str = Field(min_length=1, max_length=8000)
    contexts: list[str] = Field(min_length=1, max_length=20)
    expected_terms: list[str] = Field(default_factory=list, max_length=30)
    min_faithfulness: float = Field(default=0.75, ge=0.0, le=1.0)
    min_answer_relevance: float = Field(default=0.2, ge=0.0, le=1.0)
    use_llm_judge: bool = False
    judge_model: str | None = Field(default=None, max_length=120)


class RagAnswerEvaluationResponse(BaseModel):
    """Deterministic answer-level RAG evaluation result."""

    query: str
    metrics: dict[str, float]
    passed: bool
    matched_expected_terms: list[str]
    missing_expected_terms: list[str]
    unsupported_expected_terms: list[str]
    llm_judge: dict[str, Any] | None = None
    notes: list[str] = Field(default_factory=list)


class Competitor(BaseModel):
    """Structured competitor record exposed to the frontend."""

    brand: str
    name: str
    price: str
    power: str
    range: str
    cockpit: str
    drive: str
    advantage: str
    weakness: str
    audience: str


class AnalyzeRequest(BaseModel):
    """Request body for starting an automotive competitor analysis."""

    query: str = Field(min_length=2, max_length=500)
    project_id: str | None = None
    use_live_graph: bool = False
    use_retrieval: bool = True


class AnalyzeResponse(BaseModel):
    """Normalized analysis result returned by the API.

    `raw_result` is intentionally a string for the MVP. 真实生产版本应继续
    收敛为结构化 schema，避免前端解析不稳定的自然语言。
    """

    run_id: str
    status: Literal["completed", "mocked"]
    answer: str
    raw_result: str | None = None
    evidence: list[RetrievalHit] = Field(default_factory=list)


class WorkflowNode(BaseModel):
    """Public workflow-node state for frontend visualization."""

    name: str
    status: Literal["completed", "running", "pending"]
    elapsed: str
    detail: str
