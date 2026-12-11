"""Pydantic 数据模型：请求、响应与领域对象。"""
from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class Rhythm(str, Enum):
    relaxed = "relaxed"   # 休闲：每天约 3 个景点
    normal = "normal"     # 适中：每天约 4 个景点
    intense = "intense"   # 特种兵：每天约 5 个景点


class Transport(str, Enum):
    walk = "walk"
    transit = "transit"
    driving = "driving"


class POI(BaseModel):
    id: str
    name: str
    lat: float
    lng: float
    city: str = "广州"
    city_code: str = "guangzhou"
    district: str = ""
    categories: list[str] = Field(default_factory=list)
    rating: float = 4.5
    duration_min: int = 90          # 建议游览时长（分钟）
    ticket: float = 0.0             # 门票（ticket_currency 计价，0 = 免费）
    ticket_currency: str = "CNY"    # CNY | HKD | MOP（港澳景点本币标价）
    description: str = ""
    open_hours: str = "全天开放"
    source: str = "demo"            # demo | amap | baidu
    name_en: str = ""
    metro: str = ""                 # 最近地铁站+线路
    indoor: bool = False
    accessible: bool = True         # 无障碍
    stroller_friendly: bool = True  # 推车友好
    pet_friendly: bool = False


class Preferences(BaseModel):
    """结构化偏好：由大模型解析或规则兜底产出，均经本模型校验。"""
    days: int = Field(default=2, ge=1, le=14)
    budget: Optional[float] = Field(default=None, ge=0)
    interests: list[str] = Field(default_factory=list)
    rhythm: Rhythm = Rhythm.normal
    companions: str = "朋友"
    transport: Transport = Transport.transit
    start_point: str = "花城广场"
    cities: list[str] = Field(default_factory=lambda: ["guangzhou"])  # 城市 code 列表，顺序即游览顺序


class PlanRequest(BaseModel):
    query: str = ""                                  # 自然语言需求，可为空
    city: Optional[str] = None                       # 单城（code 或中文名），如 shenzhen / 深圳
    cities: list[str] = Field(default_factory=list)  # 多城联游（code 或中文名），优先于 city
    days: Optional[int] = Field(default=None, ge=1, le=14)
    budget: Optional[float] = Field(default=None, ge=0)
    interests: list[str] = Field(default_factory=list)
    rhythm: Optional[Rhythm] = None
    transport: Optional[Transport] = None
    companions: Optional[str] = None
    start_time: str = "09:00"
    theme_id: Optional[str] = None
    travel_date: Optional[str] = None      # YYYY-MM-DD，驱动天气/拥挤/活动
    accessible_only: bool = False
    stroller_only: bool = False
    pet_only: bool = False
    cross_validate: bool = False           # 双源交叉验证（高德×百度）


class IntercityLeg(BaseModel):
    """城际交通段：跨城日自动插入，含枢纽、方式、时长与参考票价（人民币）。"""
    from_city: str
    to_city: str
    mode: str                    # 高铁 / 城际铁路 / 地铁 / 大巴 / 轮渡 / 穿梭巴士
    from_station: str
    to_station: str
    duration_min: int            # 车程/航程（不含进出站缓冲）
    cost: float                  # 参考票价（元/人）
    note: str = ""


class TimelineItem(BaseModel):
    kind: str                    # poi | meal | transport | intercity
    title: str
    start: str                   # HH:MM
    end: str
    detail: str = ""
    poi_id: Optional[str] = None
    cost: float = 0.0
    crowd: str = ""                 # 低|中|高|极高
    warning: str = ""               # 存疑坐标等提示


class DayPlan(BaseModel):
    day: int
    city: str = "广州"
    city_code: str = "guangzhou"
    intercity: Optional[IntercityLeg] = None   # 当天开头的跨城段（首城首日为 None）
    theme: str
    pois: list[POI]
    timeline: list[TimelineItem]
    polyline: list[list[float]]          # [[lat, lng], ...] 供地图绘制
    distance_km: float
    cost: float


class BudgetBreakdown(BaseModel):
    tickets: float
    transport: float             # 市内交通
    intercity: float = 0.0       # 城际交通（高铁/大巴/轮渡等）
    meals: float
    total: float
    budget: Optional[float] = None
    within_budget: Optional[bool] = None


class WeatherInfo(BaseModel):
    city: str = "广州"
    condition: str
    temp_low: int
    temp_high: int
    wind: str = ""
    tip: str = ""
    source: str = "demo"         # demo | amap


class PlanResponse(BaseModel):
    preferences: Preferences
    days: list[DayPlan]
    budget: BudgetBreakdown
    weather: WeatherInfo
    narrative: str               # 行程解说（大模型或模板）
    mode: str                    # demo | live
    llm_used: bool = False
    notes: list[str] = Field(default_factory=list)
    provider: str = "demo"       # amap | baidu | demo
    events: list[str] = Field(default_factory=list)
    cities: list[str] = Field(default_factory=list)   # 本行程覆盖城市（中文名，游览顺序）
    tips: list[str] = Field(default_factory=list)     # 港澳证件/货币等特别提示（只提示不代办）
    data_sources: dict = Field(default_factory=dict)  # 每城数据来源标注 {code: {source,state,fetched_at,note}}


class HealthResponse(BaseModel):
    status: str = "ok"
    mode: str
    amap_enabled: bool
    baidu_enabled: bool = False
    provider: str = "demo"
    provider_fallback: str = ""  # 降级说明，如 amap 无 Key → baidu
    llm_enabled: bool
    poi_count: int
    city_count: int = 11
    restaurant_count: int = 0


class Restaurant(BaseModel):
    id: str
    name: str
    name_en: str = ""
    lat: float
    lng: float
    city: str = "广州"
    city_code: str = "guangzhou"
    district: str = ""
    cuisine: str = ""
    avg_price: float = 60.0      # 人均（currency 计价）
    currency: str = "CNY"
    signature: str = ""
    rating: float = 4.5


class Theme(BaseModel):
    id: str
    name: str
    name_en: str = ""
    description: str = ""
    days: int = 1
    interests: list[str] = Field(default_factory=list)
    rhythm: Rhythm = Rhythm.normal
    poi_ids: list[str] = Field(default_factory=list)
    cities: list[str] = Field(default_factory=lambda: ["guangzhou"])  # 覆盖城市 code
    scope: str = "广州"          # 广州 | 大湾区


class City(BaseModel):
    code: str                    # guangzhou / shenzhen / hongkong ...
    name: str
    name_en: str = ""
    lat: float                   # 市中心近似坐标（GCJ-02，港澳为 WGS-84 近似）
    lng: float
    adcode: str = ""             # 高德/百度天气用行政区划码（港澳无）
    currency: str = "CNY"        # CNY | HKD | MOP
    hub: str = ""                # 主要交通枢纽
    tagline: str = ""
    special: bool = False        # 港澳：需证件签注
    poi_count: int = 0
    restaurant_count: int = 0
