import logging

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.prebuilt import create_react_agent

from core.config import Settings
from core.model import default_model
from core.prompt.prompt_index import get_base_prompt
from react_agent.state import AutomotiveState
from react_agent.tools import search


class BaseAgent:
    """通用回答智能体，会网络搜索"""

    def __init__(self, model: ChatAnthropic | ChatOpenAI = default_model()):
        self.model = model

    async def generate_response(self, state: AutomotiveState):
        """通用回复"""
        try:
            logging.info(state)
            prompt = get_base_prompt()
            result = await create_react_agent(
                self.model, prompt=SystemMessage(content=prompt), tools=[search]
            ).ainvoke(
                {
                    "messages": getattr(
                        state,
                        "messages",
                        HumanMessage(content="直接回复，没有相关内容，不要任何解释"),
                    )
                }
            )
            logging.info(result)
            state.update_fields(
                messages=result["messages"],
                user_query=getattr(state, "messages")[-1].content,
            )
            return state

        except Exception as e:
            state.messages += [AIMessage(content=f"发生错误：{str(e)}")]
            return state
