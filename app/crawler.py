"""爬虫采集器：从公开数据源实时抓取大湾区各城市 POI / 餐厅。

通道（数据层按序尝试，见 datalayer.py）：
1. 高德 / 百度 Web 服务 API（providers.py 抽象，用户自备 Key，.env 配置）；
2. OpenStreetMap Overpass API（公开免费接口，无需 Key，默认实时源）；
3. 内置种子数据兜底（seed_data.py）。

合规：Overpass 请求带可识别 User-Agent、单请求间隔限速、结果进本地缓存
（默认 TTL 24h）避免重复抓取；OSM 数据遵循 ODbL，须署名 © OpenStreetMap contributors。
坐标：OSM 为 WGS-84，内地城市转 GCJ-02 与内部坐标系对齐，港澳保持 WGS-84 近似。
"""
from __future__ import annotations

import os
import time

import httpx

from .cities import CITY_MAP
from .coords import wgs84_to_gcj02
from .models import POI, Restaurant

# Overpass 公共实例镜像（主站常满载/限流，逐个尝试；OVERPASS_URL 可覆盖为单址）
OVERPASS_MIRRORS = [u for u in [os.getenv("OVERPASS_URL")] if u] or [
    "https://z.overpass-api.de/api/interpreter",
    "https://overpass-api.de/api/interpreter",
    "https://lz4.overpass-api.de/api/interpreter",
]
USER_AGENT = "gba-smart-travel/2.0 (open-source travel planner; contact via GitHub repo)"
MIN_INTERVAL_SEC = float(os.getenv("CRAWLER_MIN_INTERVAL_SEC", "2"))
_last_request_at = 0.0

# OSM 标签 → 本系统类别
_CATEGORY_MAP = [
    ("tourism", "attraction", "地标"), ("tourism", "museum", "博物馆"),
    ("tourism", "theme_park", "乐园"), ("tourism", "zoo", "动物"),
    ("tourism", "viewpoint", "拍照"), ("tourism", "gallery", "文化"),
    ("historic", "*", "历史"), ("leisure", "park", "自然"),
    ("leisure", "nature_reserve", "自然"), ("natural", "beach", "海滩"),
    ("amenity", "place_of_worship", "文化"),
]


# OSM 行政区名称（area 查询按市界过滤，防深港/珠澳串城）
_AREA_NAMES = {"guangzhou": "广州市", "shenzhen": "深圳市", "zhuhai": "珠海市",
               "foshan": "佛山市", "huizhou": "惠州市", "dongguan": "东莞市",
               "zhongshan": "中山市", "jiangmen": "江门市", "zhaoqing": "肇庆市",
               "hongkong": "香港", "macau": "澳門"}


def build_overpass_query(city_code: str, kind: str = "poi", limit: int = 60) -> str:
    """构造 Overpass QL：行政区内带名称的景点（poi）或餐厅（restaurant）。"""
    area = f'area["name"="{_AREA_NAMES[city_code]}"]->.a;'
    if kind == "restaurant":
        body = 'node(area.a)["amenity"~"restaurant|cafe"]["name"];'
    else:
        body = (
            'node(area.a)["tourism"~"attraction|museum|theme_park|zoo|viewpoint|gallery"]["name"];'
            'way(area.a)["tourism"~"attraction|museum|theme_park|zoo"]["name"];'
            'node(area.a)["historic"]["name"];'
            'way(area.a)["leisure"~"park|nature_reserve"]["name"];'
            'node(area.a)["natural"="beach"]["name"];'
        )
    return f"[out:json][timeout:25];{area}({body});out center {limit};"


def _categories(tags: dict) -> list[str]:
    cats = []
    for key, value, cat in _CATEGORY_MAP:
        if tags.get(key) and (value == "*" or tags[key] == value) and cat not in cats:
            cats.append(cat)
    return cats or ["地标"]


def _coords(element: dict, city_code: str) -> tuple[float, float] | None:
    lat = element.get("lat") or (element.get("center") or {}).get("lat")
    lng = element.get("lon") or (element.get("center") or {}).get("lon")
    if lat is None or lng is None:
        return None
    if CITY_MAP[city_code].special:      # 港澳无 GCJ-02 偏移
        return float(lat), float(lng)
    return wgs84_to_gcj02(float(lat), float(lng))


_NAME_BLACKLIST = ("学校", "幼儿园", "医院", "停车场", "厕所", "派出所", "加油站")


def parse_overpass_pois(payload: dict, city_code: str) -> list[POI]:
    """解析 Overpass JSON → POI 列表（纯函数，可用录制样本离线测试）。"""
    city = CITY_MAP[city_code]
    out: list[POI] = []
    seen: set[str] = set()
    for el in payload.get("elements", []):
        tags = el.get("tags") or {}
        name = tags.get("name:zh") or tags.get("name")
        coords = _coords(el, city_code)
        if not name or not coords or name in seen:
            continue
        if any(w in name for w in _NAME_BLACKLIST):
            continue
        seen.add(name)
        notable = bool(tags.get("wikidata") or tags.get("wikipedia"))
        out.append(POI(
            id=f"osm-{el.get('type', 'node')}-{el.get('id')}",
            name=name, name_en=tags.get("name:en", name),
            lat=coords[0], lng=coords[1], city=city.name, city_code=city_code,
            district=tags.get("addr:district", ""),
            categories=_categories(tags), rating=4.7 if notable else 4.3, duration_min=120,
            ticket=0.0, ticket_currency=city.currency,
            description=(tags.get("description:zh") or tags.get("description")
                         or f"OpenStreetMap 收录的{city.name}景点"),
            open_hours=tags.get("opening_hours", "以现场公告为准"),
            metro=tags.get("addr:street", "见地图导航"),
            indoor=tags.get("tourism") in ("museum", "gallery"),
            source="overpass"))
    return out


def parse_overpass_restaurants(payload: dict, city_code: str) -> list[Restaurant]:
    """解析 Overpass JSON → Restaurant 列表（纯函数）。"""
    city = CITY_MAP[city_code]
    out: list[Restaurant] = []
    seen: set[str] = set()
    for el in payload.get("elements", []):
        tags = el.get("tags") or {}
        name = tags.get("name:zh") or tags.get("name")
        coords = _coords(el, city_code)
        if not name or not coords or name in seen:
            continue
        seen.add(name)
        out.append(Restaurant(
            id=f"osm-{el.get('type', 'node')}-{el.get('id')}",
            name=name, name_en=tags.get("name:en", name),
            lat=coords[0], lng=coords[1], city=city.name, city_code=city_code,
            district=tags.get("addr:district", ""),
            cuisine=tags.get("cuisine", "本地风味").replace(";", "/"),
            avg_price=80.0, currency=city.currency,
            signature=tags.get("cuisine", "本地特色"), rating=4.4))
    return out


def _rate_limit() -> None:
    global _last_request_at
    wait = MIN_INTERVAL_SEC - (time.monotonic() - _last_request_at)
    if wait > 0:
        time.sleep(wait)
    _last_request_at = time.monotonic()


def _client(timeout: float) -> httpx.Client:
    """构造 httpx 客户端；显式取代理环境变量，避开个别环境 no_proxy 格式解析崩溃。"""
    proxy = os.getenv("HTTPS_PROXY") or os.getenv("https_proxy") \
        or os.getenv("ALL_PROXY") or os.getenv("all_proxy")
    kwargs = {"timeout": timeout, "headers": {"User-Agent": USER_AGENT}}
    ca = os.getenv("SSL_CERT_FILE") or os.getenv("REQUESTS_CA_BUNDLE")
    if ca:
        kwargs["verify"] = ca
    if proxy:
        return httpx.Client(proxy=proxy, trust_env=False, **kwargs)
    return httpx.Client(**kwargs)


def fetch_overpass(city_code: str, kind: str = "poi", limit: int = 60,
                   timeout: float = 60.0) -> dict:
    """实时抓取 Overpass（限速 + UA 标识 + 镜像轮换）。全失败抛异常，由数据层降级。"""
    query = build_overpass_query(city_code, kind, limit)
    last_exc: Exception | None = None
    for url in OVERPASS_MIRRORS:
        _rate_limit()
        try:
            with _client(timeout) as client:
                r = client.post(url, data={"data": query})
                r.raise_for_status()
                payload = r.json()
            if "elements" not in payload:
                raise RuntimeError(f"Overpass 返回异常: {str(payload)[:120]}")
            return payload
        except Exception as exc:  # 满载 502/超时/封禁 → 换镜像
            last_exc = exc
    raise RuntimeError(f"Overpass 全部镜像失败: {last_exc}")


def crawl_city_overpass(city_code: str) -> tuple[list[POI], list[Restaurant]]:
    """抓一座城市的景点 + 餐厅（两次请求，间隔限速）。"""
    pois = parse_overpass_pois(fetch_overpass(city_code, "poi"), city_code)
    rests = parse_overpass_restaurants(fetch_overpass(city_code, "restaurant"), city_code)
    return pois, rests
