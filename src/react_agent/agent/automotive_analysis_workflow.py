# ruff: noqa: D100,D102,D107,D415
import logging

from langgraph.graph import END, START, StateGraph

from core.config import Settings
from core.model import default_model
from react_agent.agent.agent_automotive_insight import AutomotiveInsightAgent
from react_agent.agent.agent_base import BaseAgent
from react_agent.agent.agent_data import DataAgent
from react_agent.agent.agent_product import ProductAnalysisAgent
from react_agent.agent.agent_product_detail import ProductDetailAgent
from react_agent.agent.agent_router import RouterAgent
from react_agent.agent.agent_search_automotive import SearchAutomotiveAgent
from react_agent.state import AutomotiveState
from react_agent.utils import get_message_text

logger = logging.getLogger(__name__)


class AutomotiveAnalysisWorkflow:
    """汽车分析工作流。"""

    def __init__(self):
        self.router_agent = RouterAgent()
        self.data_agent = DataAgent(default_model(Settings.PLATFORM_ANTHROPIC))
        self.base_agent = BaseAgent()
        self.product_analysis_agent = ProductAnalysisAgent(
            default_model(Settings.PLATFORM_ANTHROPIC, temperature=0.2)
        )
        self.automotive_insight_agent = AutomotiveInsightAgent(
            default_model(Settings.PLATFORM_ANTHROPIC, temperature=0.2)
        )
        self.search_agent = SearchAutomotiveAgent(
            default_model(Settings.PLATFORM_ANTHROPIC, temperature=0.2)
        )
        self.product_detail_agent = ProductDetailAgent()
        self.graph = None
        self._request_context = None

    def build_graph(self):
        builder = StateGraph(AutomotiveState)
        builder.add_node("data_agent", self.data_gathering_node)
        builder.add_node("product_analysis_agent", self.product_analysis_node)
        builder.add_node(
            "automotive_insight_agent", self.automotive_insight_agent_node
        )
        builder.add_node("search_agent", self.search_agent_node)
        builder.add_node("product_detail_agent", self.product_detail_node, defer=True)
        builder.add_node("no_operation_agent", self.no_operation_node)

        builder.add_edge(START, "no_operation_agent")
        builder.add_conditional_edges(
            "no_operation_agent",
            self.choose_round_time_router,
            {
                "automotive_insight_agent": "automotive_insight_agent",
                "product_detail_agent": "product_detail_agent",
            },
        )

        builder.add_edge("product_detail_agent", "data_agent")
        builder.add_edge("product_detail_agent", "search_agent")
        builder.add_edge("data_agent", "product_analysis_agent")
        builder.add_edge("search_agent", "product_analysis_agent")
        builder.add_edge("product_analysis_agent", END)
        builder.add_edge("automotive_insight_agent", END)
        return builder.compile()

    async def router_node(self, state: AutomotiveState) -> AutomotiveState:
        return await self.router_agent.analyze_user_intent(state)

    async def data_gathering_node(self, state: AutomotiveState) -> AutomotiveState:
        return await self.data_agent.data_agent_query(state)

    async def product_analysis_node(self, state: AutomotiveState) -> AutomotiveState:
        return await self.product_analysis_agent.analyze_product_advantages(state)

    async def search_agent_node(self, state: AutomotiveState) -> AutomotiveState:
        return await self.search_agent.process(state)

    async def product_detail_node(self, state: AutomotiveState) -> AutomotiveState:
        return await self.product_detail_agent.agent_product_detail(state)

    async def general_qa_node(self, state: AutomotiveState) -> AutomotiveState:
        return await self.base_agent.generate_response(state)

    async def no_operation_node(self, state: AutomotiveState) -> AutomotiveState:
        if not state.messages:
            state.user_query = ""
            return state
        state.user_query = get_message_text(state.messages[-1])
        return state

    async def choose_round_time_router(self, state: AutomotiveState) -> str:
        if state.round_time > 0:
            return "automotive_insight_agent"
        return "product_detail_agent"

    async def automotive_insight_agent_node(
        self, state: AutomotiveState
    ) -> AutomotiveState:
        return await self.automotive_insight_agent.automotive_insight_packaging(state)

    def route_analysis_type(self, state: AutomotiveState) -> str:
        router_choose = getattr(state, "route_decision", Settings.ROUTER_AGENT_BASE)
        match router_choose:
            case Settings.ROUTER_PRODUCT_ANALYSIS:
                return Settings.ROUTER_PRODUCT_ANALYSIS
            case _:
                return Settings.ROUTER_AGENT_BASE
