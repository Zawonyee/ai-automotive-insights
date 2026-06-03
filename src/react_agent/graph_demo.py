# ruff: noqa: D100,D101,D103,D415,I001,F401
from dataclasses import field
from pprint import pprint
from typing import Annotated

from langchain.chat_models import init_chat_model
from langchain.tools import tool
from langchain_mcp_adapters.client import MultiServerMCPClient
from pydantic import BaseModel
from typing_extensions import TypedDict

from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import create_react_agent

from core.config import Settings
from core.model import default_model
from core.prompt.prompt_index import get_data_agent_prompt
from react_agent.agent.agent_product_detail import ProductDetailAgent
from langchain_core.messages import HumanMessage, SystemMessage
from react_agent.agent.agent_search_automotive import SearchAutomotiveAgent
from react_agent.tools import search
from util.index import print_rich
from typing import Sequence
from langchain_core.messages import AnyMessage



class State(BaseModel):
    messages: Annotated[Sequence[AnyMessage], add_messages] = field(
        default_factory=list
    )
    user_query: str = field(default="")
    product_detail: str = field(default="")
    search_product_info: str = field(default="")
    mysql_product_info: str = field(default="")


graph_builder = StateGraph(State)


llm = default_model(Settings.PLATFORM_ANTHROPIC)


async def node_use_mcp(state:State):
        mcp_client = MultiServerMCPClient(
            {
            "mysql": {
                "command": Settings.NODE_PATH,
                "args": [Settings.MYSQL_MCP_DIST_PATH],
                "transport": "stdio",
                "env": {
                    # MySQL数据库配置
                    "MYSQL_HOST": Settings.MYSQL_HOST,
                    "MYSQL_PORT": Settings.MYSQL_PORT,
                    "MYSQL_USER": Settings.MYSQL_USER,
                    "MYSQL_PASS": Settings.MYSQL_PASS,
                    "MYSQL_DB": Settings.MYSQL_DB,
                    # MCP服务器配置
                    "ALLOW_INSERT_OPERATION": Settings.ALLOW_INSERT_OPERATION,
                    "ALLOW_UPDATE_OPERATION": Settings.ALLOW_UPDATE_OPERATION,
                    "ALLOW_DELETE_OPERATION": Settings.ALLOW_DELETE_OPERATION,
                    "MYSQL_ENABLE_LOGGING": Settings.MYSQL_ENABLE_LOGGING,
                    "MYSQL_LOG_LEVEL": Settings.MYSQL_LOG_LEVEL,
                    "PATH": "/usr/local/bin:/usr/bin:/bin",
                    "NODE_PATH": "/usr/local/lib/node_modules",
                },
            }
        }
        )

        result = await create_react_agent(
            llm,
            tools= await mcp_client.get_tools(),
            prompt=SystemMessage(content=get_data_agent_prompt()),
        ).ainvoke(
            {
                "messages": state.messages
            }
        )
        state.messages += result["messages"]
        return state


async def node_search(state: State):
    agent = create_react_agent(llm, tools=[search])
    result = await agent.ainvoke({"messages": [HumanMessage(content="国庆放假安排")]})
    state.messages += result["messages"]
    return state



@tool
def get_weather(city: str) -> str:
    """获取输入的城市天气"""
    return f"{city} 天气晴朗!"


async def node2(state:State):
    return await SearchAutomotiveAgent(default_model()).process(state)

async def node1(state: State):
    state.user_query =  getattr(state, "messages")[-1].content
    return await ProductDetailAgent(default_model()).agent_product_detail(state)

# The first argument is the unique node name
# The second argument is the function or object that will be called whenever
# the node is used.
graph_builder.add_node("node1", node1)
graph_builder.add_node("node2", node2)
graph_builder.add_node("node_use_mcp", node_use_mcp)
# graph_builder.add_node("node_search", node_search)
graph_builder.add_edge(START, "node_use_mcp")
# graph_builder.add_edge("node1", "node2")
graph_builder.add_edge("node_use_mcp", END)
graph = graph_builder.compile()
