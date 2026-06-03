"""汽车搜索智能体
从用户输入提取关键词，然后调用工具获取汽车数据
"""

import asyncio
import json
import logging
from typing import Dict

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from core.config import Settings
from core.model import default_model, openai_model
from core.prompt.prompt_get_search_key_word import SEARCH_KEY_WORD_PROMPT
from core.prompt.prompt_index import get_config_data_prompt, get_page_data_prompt
from core.redis_cache import redis_cache
from react_agent.state import AutomotiveState
from react_agent.tools import get_car_detail_config, search_car_autohome
from util.index import print_rich

logger = logging.getLogger(__name__)


class SearchAutomotiveAgent:
    """汽车搜索智能体 - 从用户输入提取关键词，调用工具获取数据"""

    def __init__(self, model: ChatAnthropic | ChatOpenAI = default_model()):
        self.model = model
        self.model_mini = openai_model(
            model_name=Settings.OPENAI_MODEL_GPT5_MINI, temperature=0.2
        )

    async def extract_keywords(self, user_input: str) -> Dict:
        """从用户输入提取关键词"""
        try:
            response = await self.model.ainvoke(
                [
                    SystemMessage(content=SEARCH_KEY_WORD_PROMPT),
                    HumanMessage(content=f"以下是用户输入：{user_input}"),
                ]
            )

            content = response.content
            if "```json" in content:
                json_str = content.split("```json")[1].split("```")[0].strip()
            else:
                json_str = content.strip()

            keywords = json.loads(json_str)
            return self._validate_params(keywords)
        except Exception as e:
            logger.error(f"关键词提取失败: {e}")
            return {"levelid": "18", "price": "15_20"}

    def _validate_params(self, keywords: Dict) -> Dict:
        """验证参数"""
        valid_params = {}
        valid_prices = [
            "0_5",
            "5_8",
            "8_10",
            "10_15",
            "15_20",
            "20_25",
            "25_35",
            "35_50",
            "50_100",
            "100_0",
        ]
        valid_levelids = [
            "1",
            "2",
            "3",
            "4",
            "5",
            "6",
            "7",
            "8",
            "9",
            "11",
            "12",
            "13",
            "14",
            "16",
            "17",
            "18",
            "19",
            "20",
            "21",
            "22",
            "23",
            "24",
            "101",
        ]

        if "price" in keywords and keywords["price"] in valid_prices:
            valid_params["price"] = keywords["price"]
        if "levelid" in keywords and keywords["levelid"] in valid_levelids:
            valid_params["levelid"] = keywords["levelid"]

        return valid_params or {"levelid": "18", "price": "15_20"}

    async def get_cached_data(self, price: str, levelid: str):
        """检查Redis缓存"""
        search_key = Settings.REDIS_KEY_LLM_SEARCH_KEY + f":{levelid}:{price}"
        config_key = (
            Settings.REDIS_KEY_LLM_AUTOMOTIVE_CONFIG_DETAIL + f":{levelid}:{price}"
        )

        search_cache = await redis_cache.get(search_key)
        config_cache = await redis_cache.get(config_key)

        if search_cache and config_cache:
            return json.loads(search_cache), json.loads(config_cache)
        return None, None

    async def get_car_data(self, keywords: Dict):
        """获取汽车数据"""
        try:
            # 调用搜索工具
            cars = await search_car_autohome.ainvoke({"filter_params": keywords})  # 汽车列表
            logger.info(f"搜索到 {len(cars)} 辆车")
            # 并发获取详细配置（全部）
            if cars:
                tasks = [
                    get_car_detail_config.ainvoke({"series_id": car.seriesid})
                    for car in cars
                ]
                # 获取到的，汽车详细配置整理
                config_results = await asyncio.gather(*tasks, return_exceptions=True)
                configs = []
                for result in config_results:
                    if not isinstance(result, Exception):
                        configs.extend(result)
                    else:
                        logger.warning(f"配置获取失败: {result}")
                logger.info(f"获取到 {len(configs)} 个配置")
            else:
                configs = []

            return cars, configs
        except Exception as e:
            logger.error(f"数据获取失败: {e}")
            return [], []

        # 获取页面汽车列表数据，整理
    async def format_page_data(self, cars):
        """LLM整理页面数据"""
        if not cars:
            return "未找到符合条件的车型-列表"
        car_info = json.dumps([car.model_dump() for car in cars], ensure_ascii=False)
        response = await self.model_mini.ainvoke(
            [
                SystemMessage(content=get_page_data_prompt()),
                HumanMessage(content=f"以下是需要整理的数据:\n{car_info}"),
            ]
        )
        return response.content

        # 获取到的，汽车详细配置整理
    async def format_config_data(self, car_config):
        """LLM整理详细参数数据"""
        if not car_config:
            return "未获取到详细配置信息"

        response = await self.model_mini.ainvoke(
            [
                SystemMessage(content=get_config_data_prompt()),
                HumanMessage(content=f"按照要求获取以下内容中的的信息:\n{car_config}"),
            ]
        )
        return response.content

    async def cache_results(
        self, price: str, levelid: str, page_content: str, config_content: str
    ):
        """缓存结果"""
        search_key = f"REDIS_KEY_LLM_SEARCH_KEY:{price}:{levelid}"
        config_key = f"REDIS_KEY_LLM_AUTOMOTIVE_CONFIG_DETAIL:{price}:{levelid}"

        await redis_cache.set(search_key, json.dumps(page_content), 3600)  # 1小时
        await redis_cache.set(config_key, json.dumps(config_content), 3600)  # 1小时

    async def process(self, state: AutomotiveState) -> AutomotiveState:
        """主流程"""
        try:
            product_info_to_keyword = getattr(state,"product_detail") + getattr(state,'mysql_product_info')

            # 1. 提取关键词
            keywords = await self.extract_keywords(product_info_to_keyword)
            price = keywords.get("price", "15_20")
            levelid = keywords.get("levelid", "18")

            # 2. 检查缓存
            cached_page, cached_config = await self.get_cached_data(price, levelid)
            if cached_page and cached_config:
                final_content = f"{cached_page}\n\n---\n\n{cached_config}"
                state.search_product_info = final_content
                return state

            # 3. 获取数据 获取列表和每辆车的详情 工具
            cars, configs = await self.get_car_data(keywords)
            # 4. LLM整理数据（并发执行） 整理列表车信息 llm
            page_format_result =  await self.format_page_data(cars)
            # 5. LLM整理数据（并发执行） 整理每辆车的详情 llm
            config_contents_task = [
                self.format_config_data(config)
                for config in configs[:20]
            ]
            if config_contents_task:
                try:
                    car_config_list_result = await asyncio.gather(*config_contents_task)
                except Exception as e:
                    logger.error(f"整理详细配置数据失败: {e}")
                    car_config_list_result = []
            else:
                car_config_list_result = []


            # 5. 缓存结果（只有成功获取到数据才缓存）
            if cars and configs:
                await self.cache_results(price, levelid, page_format_result,car_config_list_result)

            # 6. 整合内容存储到state
            final_content = f"{page_format_result}\n\n---\n\n{car_config_list_result}"

            state.search_product_info = final_content

            return state

        except Exception as e:
            logger.error(f"处理失败: {e}")
            state.search_product_info = f"搜索失败: {str(e)}"
            return state
