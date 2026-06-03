from langchain_anthropic import ChatAnthropic
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from core.config import Settings
from core.model import default_model
from core.prompt.prompt_index import get_router_prompt
from react_agent.state import AutomotiveState
from react_agent.utils import get_message_text


class RouterAgent:
    """路由智能体，负责用户意图分析和路径决策"""

    def __init__(self, model: ChatAnthropic | ChatOpenAI = default_model()) -> None:
        self.model = model

    async def analyze_user_intent(self, state: AutomotiveState) -> AutomotiveState:
        """分析用户意图，返回路径决策"""
        try:
            response = await self.model.ainvoke(
                [
                    SystemMessage(content=get_router_prompt()),
                    getattr(
                        state, "messages", HumanMessage(content="直接返回：通用回答")
                    )[-1],
                ]
            )
            state.update_fields(
                messages=AIMessage(content=f"意图识别-路由选择：{response.content}"),
                route_decision=Settings.validate_router_agents(response.content),
                user_query=get_message_text(getattr(state, "messages")[-1]),
            )
            return state
        except Exception as e:
            state.messages += [AIMessage(content=f"发生错误：{str(e)}")]
            return state
