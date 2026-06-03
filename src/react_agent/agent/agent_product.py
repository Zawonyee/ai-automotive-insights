from typing import Any

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.prebuilt import create_react_agent

from core.model import default_model
from core.prompt.prompt_index import (
    get_product_analysis_prompt,
    get_product_info_prompt,
)
from react_agent.state import AutomotiveState


class ProductAnalysisAgent:
    """产品智能体，负责分析产品数据"""

    def __init__(self, model: ChatAnthropic | ChatOpenAI = default_model()):
        self.model = model

    async def analyze_product_advantages(
        self, state: AutomotiveState
    ) -> dict[str, Any]:
        source_user_query = getattr(state, "user_query")
        product_detail = getattr(state, "product_detail")
        product_name = getattr(state, "product_name")
        mysql_product_info = getattr(state, "mysql_product_info")
        search_product_info = getattr(state, "search_product_info")


        # product_info = get_product_info_prompt(source_product_data)
        # 先获取产品分析内容
        # product_info_llm = await self.model.ainvoke(product_info)
        # product_info_result = product_info_llm.content

        react_agent = await create_react_agent(
            model=self.model,
            prompt=SystemMessage(
                content=get_product_analysis_prompt()
            ),
            tools=[],
        ).ainvoke(
            {
                "messages": HumanMessage(
                    content=f"""
                    这是原始用户需求：{source_user_query}，
                    这是用户产品的详情:{product_detail}，
                    这是用户产品的名称:{product_name}，
                    这是从数据库查询到的产品信息:{mysql_product_info}，
                    这是从搜索获取的产品信息:{search_product_info}，
                    请你根据用户需求、产品详情、产品名称、数据库中的产品信息、搜索获取的产品信息，进行产品力分析，markdown 格式返回结果
                    """
                )
            }
        )
        state.messages += react_agent["messages"]
        state.round_time +=1 # 对话轮回次数+1
        return state
