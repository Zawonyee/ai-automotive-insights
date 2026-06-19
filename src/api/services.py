"""Application service layer for the HTTP API.

Service 层隔离了 Web 框架和 LangGraph。这样路由只处理 HTTP 细节，
业务调用可以被单元测试复用，也方便未来替换为队列、缓存或数据库。
"""

from uuid import uuid4

from langchain_core.messages import HumanMessage
from sqlalchemy.orm import Session

from api.demo_data import (
    DEMO_COMPETITORS,
    DEMO_DATA_SOURCES,
    DEMO_PROJECT,
    DEMO_WORKFLOW_NODES,
)
from api.models import Project
from api.retrieval import retrieve_relevant_chunks
from api.schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    Competitor,
    DataSource,
    ProjectSummary,
    RetrievalHit,
    WorkflowNode,
)
from react_agent.graph import get_workflow


def get_project_summary() -> ProjectSummary:
    """Return the current project summary."""
    return DEMO_PROJECT


def get_project_summary_for_model(project: Project) -> ProjectSummary:
    """Build the workspace summary for a persisted project."""
    return ProjectSummary(
        id=project.id,
        name=project.name,
        description=project.description or "用户创建的竞品分析项目",
        updated_at=project.updated_at.date().isoformat(),
        ingestion_progress=DEMO_PROJECT.ingestion_progress,
    )


def list_competitors() -> list[Competitor]:
    """Return structured competitor rows for the matrix view."""
    return DEMO_COMPETITORS


def list_workflow_nodes() -> list[WorkflowNode]:
    """Return public workflow states for frontend visualization."""
    return DEMO_WORKFLOW_NODES


def list_data_sources() -> list[DataSource]:
    """Return available and planned RAG data sources."""
    return DEMO_DATA_SOURCES


async def run_analysis(
    request: AnalyzeRequest,
    project_id: str | None = None,
    db: Session | None = None,
) -> AnalyzeResponse:
    """Run a competitor analysis or return a deterministic demo answer.

    Live graph calls can be slow, paid, and dependent on API keys.  The explicit
    flag keeps demos predictable while still providing a real integration path.
    """
    run_id = str(uuid4())
    retrieval_project_id = project_id or request.project_id
    evidence = (
        retrieve_relevant_chunks(request.query, limit=4, project_id=retrieval_project_id, db=db)
        if request.use_retrieval
        else []
    )
    citation_text = _format_citation_text(evidence)
    if not request.use_live_graph:
        return AnalyzeResponse(
            run_id=run_id,
            status="mocked",
            answer=(
                "已生成演示分析：当前新能源中型 SUV 竞争焦点集中在智驾体验、"
                "补能效率和家庭座舱场景，建议优先打造可被用户感知的差异化证据。"
                f"{citation_text}"
            ),
            raw_result=None,
            evidence=evidence,
        )

    workflow = get_workflow()
    result = await workflow.graph.ainvoke(
        {"messages": [HumanMessage(content=request.query)]}
    )
    answer = str(result.get("messages", [""])[-1])
    return AnalyzeResponse(
        run_id=run_id,
        status="completed",
        answer=f"{answer}{citation_text}",
        raw_result=str(result),
        evidence=evidence,
    )


def _format_citation_text(evidence: list[RetrievalHit]) -> str:
    """Format evidence citations for API answers."""
    citations = [hit.citation for hit in evidence if hit.citation]
    if not citations:
        return ""
    return "\n\n证据引用：" + "；".join(citations[:4])
