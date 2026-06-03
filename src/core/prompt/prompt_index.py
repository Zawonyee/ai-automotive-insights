from core.prompt.prompt_automotive_insight_packaging import AUTOMOTIVE_INSIGHT_PACKAGING_PROMPT
from core.prompt.prompt_base import BASE_PROMPT
from core.prompt.prompt_common import CAR_LEVEL_STANDARDS, PEPPA_CASE_EXAMPLES
from core.prompt.prompt_data_agent import DATA_AGENT_PROMPT
from core.prompt.prompt_get_search_key_word import (
    CONFIG_DATA_PROMPT,
    PAGE_DATA_PROMPT,
    SEARCH_KEY_WORD_PROMPT,
)
from core.prompt.prompt_product_analysis import PRODUCT_ANALYSIS_PROMPT
from core.prompt.prompt_product_detail import PRODUCT_DETAIL_PROMPT
from core.prompt.prompt_product_info import PRODUCT_INFO_PROMPT
from core.prompt.prompt_router_agent import ROUTER_AGENT_PROMPT


def get_product_detail_prompt() -> str:
    return PRODUCT_DETAIL_PROMPT.format()

def get_page_data_prompt() -> str:
    return PAGE_DATA_PROMPT.format()


def get_config_data_prompt() -> str:
    return CONFIG_DATA_PROMPT.format()


def get_search_key_word_prompt() -> str:
    return SEARCH_KEY_WORD_PROMPT.format()


# 获取路由prompt
def get_base_prompt() -> str:
    return BASE_PROMPT.format()


def get_data_agent_prompt() -> str:
    return DATA_AGENT_PROMPT.format(car_level_standards=CAR_LEVEL_STANDARDS)


def get_product_info_prompt(source_product_data: str) -> str:
    return PRODUCT_INFO_PROMPT.format(source_product_data=source_product_data)


def get_router_prompt() -> str:
    """获取路由提示词"""
    return ROUTER_AGENT_PROMPT.format()


# 获取产品分析prompt
def get_product_analysis_prompt() -> str:
    """获取产品分析提示词"""
    return PRODUCT_ANALYSIS_PROMPT.format()


# 获取市场洞察&包装 prompt
def get_automotive_insight_packaging_prompt() -> str:
    """获取营销包装提示词"""
    return AUTOMOTIVE_INSIGHT_PACKAGING_PROMPT.format()
