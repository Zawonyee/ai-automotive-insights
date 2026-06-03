from dataclasses import dataclass
from typing import List, Optional

from pydantic import BaseModel, Field


@dataclass
class CarFilterParams:
    """汽车筛选参数"""

    price: Optional[str] = None  # 价格区间，如 "15_20"
    levelid: Optional[str] = None  # 车型级别，如 "101"
    country: Optional[str] = None  # 国别
    structid: Optional[str] = None  # 车身结构
    deliverycapacity: Optional[str] = None  # 排量
    seatsnum: Optional[str] = None  # 座位数
    flowmode: Optional[str] = None  # 进气形式
    fueltypedetail: Optional[str] = None  # 能源类型
    driveform: Optional[str] = None  # 驱动方式
    gearbox: Optional[str] = None  # 变速箱
    productype: Optional[str] = None  # 生产方式
    mainconfig: Optional[str] = None  # 配置


class CarSeriesInfo(BaseModel):
    """车系信息数据模型"""

    seriesid: int
    seriesname: str
    seriesimg: str
    seriesminprice: int
    seriesmaxprice: int
    average: float
    specnum: int
    fctname: str
    levelname: str
    structure: str
    displacement: str
    transmission: str
    newenergy: int


class FilterOption(BaseModel):
    """筛选选项基础模型"""

    value: str = Field(description="筛选值")
    name: str = Field(description="显示名称")
    default: bool = Field(default=False, description="是否默认选项")


class CarLevelChild(BaseModel):
    """车型级别子选项"""

    value: str = Field(description="子级别值")
    name: str = Field(description="子级别名称")


class CarLevelOption(BaseModel):
    """车型级别选项"""

    value: str = Field(description="级别值")
    name: str = Field(description="级别名称")
    default: bool = Field(default=False, description="是否默认选项")
    children: List[CarLevelChild] = Field(
        default_factory=list, description="子级别列表"
    )


class AutohomeFilterConfig(BaseModel):
    """汽车之家筛选配置 - 固定参数"""

    # 价格区间配置（固定）
    PRICE_RANGES: List[FilterOption] = Field(
        default=[
            FilterOption(value="", name="不限", default=True),
            FilterOption(value="0_5", name="5万以下"),
            FilterOption(value="5_8", name="5-8万"),
            FilterOption(value="8_10", name="8-10万"),
            FilterOption(value="10_15", name="10-15万"),
            FilterOption(value="15_20", name="15-20万"),
            FilterOption(value="20_25", name="20-25万"),
            FilterOption(value="25_35", name="25-35万"),
            FilterOption(value="35_50", name="35-50万"),
            FilterOption(value="50_100", name="50-100万"),
            FilterOption(value="100_0", name="100万以上"),
        ]
    )

    # 车型级别配置（固定）
    CAR_LEVELS: List[CarLevelOption] = Field(
        default=[
            CarLevelOption(value="", name="不限", default=True, children=[]),
            CarLevelOption(
                value="101",
                name="轿车",
                children=[
                    CarLevelChild(value="1", name="微型车"),
                    CarLevelChild(value="2", name="小型车"),
                    CarLevelChild(value="3", name="紧凑型车"),
                    CarLevelChild(value="4", name="中型车"),
                    CarLevelChild(value="5", name="中大型车"),
                    CarLevelChild(value="6", name="大型车"),
                ],
            ),
            CarLevelOption(
                value="9",
                name="SUV",
                children=[
                    CarLevelChild(value="16", name="小型SUV"),
                    CarLevelChild(value="17", name="紧凑型SUV"),
                    CarLevelChild(value="18", name="中型SUV"),
                    CarLevelChild(value="19", name="中大型SUV"),
                    CarLevelChild(value="20", name="大型SUV"),
                ],
            ),
            CarLevelOption(
                value="8",
                name="MPV",
                children=[
                    CarLevelChild(value="21", name="紧凑型MPV"),
                    CarLevelChild(value="22", name="中型MPV"),
                    CarLevelChild(value="23", name="中大型MPV"),
                    CarLevelChild(value="24", name="大型MPV"),
                ],
            ),
            CarLevelOption(value="7", name="跑车", children=[]),
            CarLevelOption(value="11", name="微面", children=[]),
            CarLevelOption(value="12", name="微卡", children=[]),
            CarLevelOption(value="13", name="轻客", children=[]),
            CarLevelOption(value="14", name="皮卡", children=[]),
        ]
    )


class SmartFilterParams(BaseModel):
    """智能筛选参数生成器"""

    target_price: Optional[int] = Field(None, description="目标车型价格(万)")
    target_level: Optional[str] = Field(None, description="目标车型级别")
    target_level_name: Optional[str] = Field(None, description="目标车型级别名称")

    def generate_filter_params(self) -> dict:
        """根据目标车型信息生成筛选参数"""
        filter_params = {}

        # 根据目标价格生成价格筛选范围
        if self.target_price:
            price_filter = self._get_price_range(self.target_price)
            if price_filter:
                filter_params["price"] = price_filter

        # 根据目标级别生成级别筛选
        if self.target_level:
            filter_params["levelid"] = self.target_level

        return filter_params

    def _get_price_range(self, target_price: int) -> Optional[str]:
        """根据目标价格获取合适的价格区间"""
        price_ranges = [
            (0, 5, "0_5"),
            (5, 8, "5_8"),
            (8, 10, "8_10"),
            (10, 15, "10_15"),
            (15, 20, "15_20"),
            (20, 25, "20_25"),
            (25, 35, "25_35"),
            (35, 50, "35_50"),
            (50, 100, "50_100"),
            (100, 999, "100_0"),
        ]

        for min_price, max_price, range_value in price_ranges:
            if min_price <= target_price < max_price:
                return range_value

        return None

    @staticmethod
    def extract_price_from_string(price_str: str) -> Optional[int]:
        """从价格字符串中提取价格数值(万元)"""
        if not price_str:
            return None

        try:
            # 去除非数字字符，提取价格
            import re

            numbers = re.findall(r"\d+\.?\d*", str(price_str))
            if numbers:
                price = float(numbers[0])
                # 如果价格大于1000，可能是以元为单位，转换为万元
                if price > 1000:
                    price = price / 10000
                return int(price)
        except:
            pass
        return None

    @staticmethod
    def map_level_to_autohome(level_name: str) -> Optional[str]:
        """将数据库车型级别映射到汽车之家级别代码"""
        level_mapping = {
            # 轿车级别映射
            "微型车": "1",
            "小型车": "2",
            "紧凑型车": "3",
            "中型车": "4",
            "中大型车": "5",
            "大型车": "6",
            # SUV级别映射
            "小型SUV": "16",
            "紧凑型SUV": "17",
            "中型SUV": "18",
            "中大型SUV": "19",
            "大型SUV": "20",
            # MPV级别映射
            "紧凑型MPV": "21",
            "中型MPV": "22",
            "中大型MPV": "23",
            "大型MPV": "24",
            # 其他级别
            "跑车": "7",
            "微面": "11",
            "微卡": "12",
            "轻客": "13",
            "皮卡": "14",
        }

        return level_mapping.get(level_name)
