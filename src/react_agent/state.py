"""Define the state structures for the agent."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Sequence

from langchain_core.messages import AnyMessage
from langgraph.graph import add_messages
from langgraph.managed import IsLastStep
from typing_extensions import Annotated

# @dataclass
# class StateState(TypedDict):
#     messages:Annotated[list,add_messages]
#     user_query:str

# @dataclass
# class StateInputState(TypedDict):
#     messages:Annotated[Sequence[AnyMessage],add_messages]
#     user_query:str

# @dataclass
# class StateConfiguration(TypedDict):
#     system_prompt:str = field(
#         default=prompts.SYSTEM_PROMPT
#     )
#     model:str = field(
#         default="anthropic/claude-3-5-sonnet-20240620"
#     )
#     max_search_results:int = field(
#         default=10
#     )

@dataclass
class InputState:
    """定义agent的输入状态，代表与外部世界的接口.

    这个类用于定义初始状态和输入数据的结构。
    """

    messages: Annotated[Sequence[AnyMessage], add_messages] = field(
        default_factory=list
    )

def merge_strings(left: str, right: str) -> str:
    """合并字符串，保留最新非空值"""
    return right if right else left

def merge_int(left: int, right: int) -> int:
    """合并整数，保留最新非空值"""
    return right if right else left

@dataclass
class AutomotiveState(InputState):

    round_time:Annotated[int,merge_int] = field(default=0)
    """轮回次数"""

    user_query: Annotated[str, merge_strings] = field(default="")
    """用户原始查询内容"""

    product_name: Annotated[str, merge_strings] = field(default="")
    """产品名称"""

    product_detail: Annotated[str, merge_strings] = field(default="")
    """从汽车之家获取的产品详情"""

    mysql_product_info: Annotated[str, merge_strings] = field(default="")
    """从数据库查询到的产品信息"""

    search_product_info: Annotated[str, merge_strings] = field(default="")
    """从搜索获取的产品信息"""

    def update_fields(self, **kwargs):
        """一次性更新多个字段"""
        for key, value in kwargs.items():
            setattr(self, key, value)
