from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class CarBrand(BaseModel):
    id: Optional[int] = Field(None, description="主键ID")
    brand: Optional[str] = Field(None, max_length=100, description="品牌")
    model: Optional[str] = Field(None, max_length=100, description="车型")
    vehicle_level: Optional[str] = Field(None, max_length=50, description="车辆级别")
    category: Optional[str] = Field(None, max_length=50, description="分类")
    sheet_source: Optional[str] = Field(
        None, max_length=50, description="数据来源工作表"
    )
    created_at: Optional[datetime] = Field(None, description="创建时间")
    reference_link: Optional[str] = Field(None, description="参考链接")
    seriesid: Optional[str] = Field(None, max_length=20, description="车系ID")

    class Config:
        from_attributes = True
        json_encoders = {datetime: lambda dt: dt.isoformat() if dt else None}
