import asyncio

from api.schemas import AnalyzeRequest
from api.services import (
    get_project_summary,
    list_competitors,
    list_data_sources,
    list_workflow_nodes,
    run_analysis,
)


def test_project_summary_contract() -> None:
    project = get_project_summary()

    assert project.id
    assert 0 <= project.ingestion_progress <= 100


def test_competitors_contract() -> None:
    competitors = list_competitors()

    assert competitors
    assert competitors[0].name
    assert competitors[0].advantage


def test_workflow_nodes_contract() -> None:
    nodes = list_workflow_nodes()

    assert nodes
    assert {node.status for node in nodes} <= {"completed", "running", "pending"}


def test_data_sources_contract() -> None:
    sources = list_data_sources()

    assert sources
    assert {source.integration_status for source in sources} >= {"active", "planned"}
    assert all(0 <= source.reliability <= 100 for source in sources)


def test_mock_analysis_does_not_call_live_graph() -> None:
    response = asyncio.run(
        run_analysis(
            AnalyzeRequest(query="分析新能源中型 SUV 竞品", use_live_graph=False)
        )
    )

    assert response.status == "mocked"
    assert response.run_id
    assert "新能源中型 SUV" in response.answer
