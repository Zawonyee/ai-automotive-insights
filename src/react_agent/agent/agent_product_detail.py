# ruff: noqa: D100,D101,D102,D107
from langchain.chat_models.base import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from core.model import default_model
from core.prompt.prompt_index import get_product_detail_prompt
from react_agent.state import AutomotiveState
from react_agent.tools import get_product_seriesid, search
from react_agent.utils import get_message_text


class ProductDetailAgent:
    def __init__(self, model: BaseChatModel = default_model()):
        self.model = model

    async def agent_product_detail(self, state: AutomotiveState) -> AutomotiveState:
        try:
            user_query = (
                get_message_text(state.messages[-1]) if state.messages else state.user_query
            )
            if not user_query:
                return state

            product_name = await self.model.ainvoke(
                [
                    SystemMessage(
                        content="用户提问中的内容中的产品名称，是要用户主要的产品，只要返回一个，不要任何解释"
                    ),
                    HumanMessage(content=f"以下是用户输入：{user_query}"),
                ]
            )

            seriesid = await get_product_seriesid(product_name.content)
            if not seriesid:
                return state

            product_url = f"https://www.autohome.com.cn/config/series/{seriesid}.html"
            web_result = await search.ainvoke(product_url)
            product_detail = await self.model.ainvoke(
                [
                    SystemMessage(content=get_product_detail_prompt()),
                    HumanMessage(content=f"按照要求获取以下内容中的的信息：{web_result}"),
                ]
            )

            state.product_detail = product_detail.content
            state.product_name = product_name.content
            return state
        except Exception as e:
            state.messages += [AIMessage(content=f"发生错误：{str(e)}")]
            return state
