import logging

from langchain.chat_models.base import BaseChatModel
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.prebuilt import create_react_agent

from core.model import default_model
from core.prompt.prompt_index import get_automotive_insight_packaging_prompt
from react_agent.state import AutomotiveState

logger = logging.getLogger(__name__)


class AutomotiveInsightAgent:
    """汽车洞察，生成包装方案"""

    def __init__(self, model: BaseChatModel= default_model()):
        self.model = model

    async def automotive_insight_packaging(self, state: AutomotiveState) -> AutomotiveState:
        try:
            react_agent = await create_react_agent(
                model=self.model,
                prompt=SystemMessage(content=get_automotive_insight_packaging_prompt()),
                tools=[],
            ).ainvoke(
                {
                    "messages": state.messages
                }
            )
            state.messages += react_agent["messages"]
            # state.round_time += 1  # 移除这行，因为第二轮不需要再增加
            return state
        except Exception as e:
            state.messages += [AIMessage(content=f"发生错误：{str(e)}")]
            return state
