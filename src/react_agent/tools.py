"""This module provides example tools for web scraping and search functionality.

It includes a basic Tavily search function (as an example)

These tools are intended as free examples to get started. For production use,
consider implementing more robust and specialized tools tailored to your needs.
"""

import json
import logging
from typing import Any, Callable, Dict, List, Optional, cast
from urllib.parse import urlencode, quote

from langchain.tools import tool
from langchain_tavily import TavilySearch  # type: ignore[import-not-found]

from core.config import Settings
from core.redis_cache import redis_cache
from react_agent.configuration import Configuration
from schema.scheam_autohmoe_detail_search import CarConfiguration
from schema.schema_autohome_search import CarSeriesInfo
from util.index import (
    extract_car_config_list,
    extract_car_series_list,
    make_http_request,
    print_rich,
)

logger = logging.getLogger(__name__)


def _get_cache_key(filter_params: Dict[str, str]) -> str:
    """生成搜索缓存key"""
    filter_string = (
        "-".join([f"{k}_{v}" for k, v in filter_params.items() if v]) or "x-x-x-x"
    )
    return Settings.REDIS_KEY_AUTOMOTIVE_SEARCH_DATA + f":{filter_string}"


async def get_product_seriesid(product_name: str) -> int:
    """根据产品名称获取汽车之家系列ID

    Args:
        product_name (str): 产品名称

    Returns:
        int: 匹配的系列ID，如果没有找到返回0
    """
    cache_key = Settings.REDIS_KEY_LLM_SEARCH_KEY + f":{product_name}"
    if cached := await redis_cache.get(cache_key):
        return int(cached)

    search_params = {
        "chl": "", "plat": "pc", "pf": "h5", "bbsId": "", "q": product_name,
        "offset": 0, "size": 10, "modify": "0", "cityid": 440100,
        "perscont": "1", "version": "1.0.3", "box_count": 0
    }

    ext_encoded = quote(json.dumps(search_params, ensure_ascii=False))
    full_url = f"https://sou.api.autohome.com.cn/v1/search?pid=90300022&ext={ext_encoded}"

    headers = {
        'accept': 'application/json, text/plain, */*',
        'origin': 'https://sou.autohome.com.cn',
        'referer': 'https://sou.autohome.com.cn/',
        'user-agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
    }

    result = await make_http_request(url=full_url, headers=headers)
    if result["success"]:
        data = json.loads(result["data"])
        matchwordid = data.get("result", {}).get("matchinfo", {}).get("matchwordid", 0)
        await redis_cache.set(cache_key, str(matchwordid), 3600)
        return matchwordid

    return 0


# 汽车之家范围搜索
@tool
async def search_car_autohome(filter_params: Dict[str, str]) -> List[CarSeriesInfo]:
    """从汽车之家搜索汽车信息

    Args:
        filter_params (Dict[str, str]): 筛选参数，如 {"levelid": "9", "price": "15_20"}

    Returns:
        List[CarSeriesInfo]: 汽车系列信息列表
    """
    try:
        # 先查缓存
        cache_key = _get_cache_key(filter_params)
        if car_info_cache := await redis_cache.get(cache_key):
            return [CarSeriesInfo(**car) for car in json.loads(car_info_cache)]

        # 构建筛选器字符串 - 使用固定顺序
        param_order = ['levelid', 'price', 'brandid', 'seriesid', 'country', 'structid', 'fueltype']
        filter_parts = []

        for key in param_order:
            if key in filter_params and filter_params[key]:
                filter_parts.append(f"{key}_{filter_params[key]}")

        filter_string = "-".join(filter_parts) if filter_parts else "x-x-x-x"

        # 构建URL - 更新为最新版本
        base_url = "https://www.autohome.com.cn/_next/data/nextweb-prod-c_1.0.184-p_1.108.0/price"
        url_path = f"{filter_string}.json"

        # 构建查询参数
        query_params = {"type": "oil", "filter": filter_string}
        full_url = f"{base_url}/{url_path}?{urlencode(query_params)}"
        print_rich(full_url,"汽车列表——full_url")
        # 设置请求头 - 根据最新curl请求更新
        headers = {
            "accept": "*/*",
            "accept-language": "zh-CN,zh;q=0.9,en-US;q=0.8,en;q=0.7,zh-TW;q=0.6",
            "referer": f"https://www.autohome.com.cn/price/{filter_string}",
            "sec-ch-ua": '"Not;A=Brand";v="99", "Google Chrome";v="139", "Chromium";v="139"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"macOS"',
            "sec-fetch-dest": "empty",
            "sec-fetch-mode": "cors",
            "sec-fetch-site": "same-origin",
            "user-agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/139.0.0.0 Safari/537.36",
            "x-nextjs-data": "1",
        }

        # 发起请求
        result = await make_http_request(url=full_url, headers=headers)
        if result["success"]:
            try:
                data = json.loads(result["data"])
                car_series_list = extract_car_series_list(data)

                # 确保返回的对象有正确的属性
                validated_list = []
                for car_series in car_series_list:
                    # 创建新的CarSeriesInfo对象，确保所有必需属性都存在
                    validated_car_series = CarSeriesInfo(
                        seriesid=getattr(car_series, "seriesid", 0),
                        seriesname=getattr(car_series, "seriesname", ""),
                        seriesimg=getattr(car_series, "seriesimg", ""),
                        seriesminprice=getattr(car_series, "seriesminprice", 0),
                        seriesmaxprice=getattr(car_series, "seriesmaxprice", 0),
                        average=getattr(car_series, "average", 0.0),
                        specnum=getattr(car_series, "specnum", 0),
                        fctname=getattr(car_series, "fctname", ""),
                        levelname=getattr(car_series, "levelname", ""),
                        structure=getattr(car_series, "structure", ""),
                        displacement=getattr(car_series, "displacement", ""),
                        transmission=getattr(car_series, "transmission", ""),
                        newenergy=getattr(car_series, "newenergy", 0),
                    )
                    validated_list.append(validated_car_series)

                # 工具调用完，数据存缓存
                await redis_cache.set(
                    cache_key,
                    json.dumps([car.model_dump() for car in validated_list]),
                    3600,
                )

                return validated_list
            except json.JSONDecodeError as e:
                raise Exception(f"JSON解析失败: {str(e)}")
            except Exception as e:
                raise Exception(f"数据处理失败: {str(e)}")
        else:
            raise Exception(f"HTTP请求失败: {result.get('error', '未知错误')}")
    except Exception as e:
        logger.error(f"汽车之家搜索工具执行失败: {e}")
        # 返回空列表而不是抛出异常，提高容错性
        return []


# 详细参数内容搜索
@tool
async def get_car_detail_config(series_id: int) -> List[CarConfiguration]:
    """获取汽车之家车型详细配置信息

    Args:
        series_id (int): 车系ID

    Returns:
        List[CarConfiguration]: 车型配置信息列表
    """
    # 先查缓存
    cache_key = Settings.REDIS_KEY_AUTOMOTIVE_CONFIG_DETAIL + f":{series_id}"
    if config_cache := await redis_cache.get(cache_key):
        return [CarConfiguration(**config) for config in json.loads(config_cache)]

    # 构建URL
    url = f"https://car-web-api.autohome.com.cn/car/param/getParamConf?mode=1&site=1&seriesid={series_id}"
    print_rich(url,"汽车详细配置——url")
    # 设置请求头
    headers = {
        "accept": "application/json",
        "accept-language": "zh-CN,zh;q=0.9,en-US;q=0.8,en;q=0.7,zh-TW;q=0.6",
        "origin": "https://www.autohome.com.cn",
        "priority": "u=1, i",
        "referer": "https://www.autohome.com.cn/",
        "sec-ch-ua": '"Not)A;Brand";v="8", "Chromium";v="138", "Google Chrome";v="138"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": '"macOS"',
        "sec-fetch-dest": "empty",
        "sec-fetch-mode": "cors",
        "sec-fetch-site": "same-site",
        "user-agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/138.0.0.0 Safari/537.36",
    }

    # 发起请求
    result = await make_http_request(url=url, headers=headers)
    if result["success"]:
        try:
            data = json.loads(result["data"])
            config_list = extract_car_config_list(data)

            # 工具调用完，数据存缓存
            await redis_cache.set(
                cache_key,
                json.dumps([config.model_dump() for config in config_list]),
                7200,
            )

            return config_list
        except json.JSONDecodeError as e:
            raise Exception(f"JSON解析失败: {str(e)}")
    else:
        raise Exception(f"HTTP请求失败: {result.get('error', '未知错误')}")


@tool
async def search_car_autohome_multi_pages(
    filter_params: Dict[str, str], max_pages: int = 5) -> List[CarSeriesInfo]:
    """批量获取汽车之家多页数据

    Args:
        filter_params (Dict[str, str]): 筛选参数
        max_pages (int): 最大页数，默认5页

    Returns:
        List[CarSeriesInfo]: 汽车系列信息列表
    """
    import asyncio

    all_results = []

    # 控制并发数，避免触发反爬虫
    concurrent_limit = min(Settings.AUTOHOME_CONCURRENT_LIMIT, max_pages)

    # 逐页获取数据，而不是并发获取
    for page in range(1, max_pages + 1):
        try:
            # 获取单页数据
            page_results = await search_car_autohome.ainvoke(
                {"filter_params": filter_params}
            )
            if isinstance(page_results, list):
                all_results.extend(page_results)

            # 页面间延迟，避免被限流
            await asyncio.sleep(0.3)
        except Exception as e:
            logger.error(f"获取第{page}页数据失败: {e}")
            continue

    return all_results


@tool
async def search(query: str) -> Optional[dict[str, Any]]:
    """Search for general web results.

    This function performs a search using the Tavily search engine, which is designed
    to provide comprehensive, accurate, and trusted results. It's particularly useful
    for answering questions about current events.
    """
    configuration = Configuration.from_context()
    wrapped = TavilySearch(max_results=configuration.max_search_results)
    return cast(dict[str, Any], await wrapped.ainvoke({"query": query}))


TOOLS: List[Callable[..., Any]] = [
    search,
    get_car_detail_config,
    search_car_autohome,
    search_car_autohome_multi_pages,
]
