"""双地图服务商架构：统一接口 + 高德 / 百度 / 演示三实现 + 自动降级 + 双源交叉验证。

v2.0：全部接口带 city_code 参数（大湾区 9+2），高德用城市名/adcode、百度用 region。

内部坐标统一 GCJ-02；百度接口出入参做 BD-09 转换（见 coords.py）。
环境变量：MAP_PROVIDER=auto|amap|baidu|demo（默认 auto：高德→百度→演示）。
"""
from __future__ import annotations

import os
from abc import ABC, abstractmethod

import httpx

from .coords import bd09_to_gcj02, gcj02_to_bd09
from .cities import CITY_MAP, resolve_city
from .data import POIS
from .models import POI, Transport, WeatherInfo
from .planner import demo_weather, haversine_km, travel_minutes

GUANGZHOU_ADCODE = "440100"


def _city(city_code: str):
    return CITY_MAP.get(resolve_city(city_code) or "guangzhou", CITY_MAP["guangzhou"])


class MapProvider(ABC):
    name = "demo"

    @abstractmethod
    async def search_pois(self, keyword: str, limit: int = 20,
                          city_code: str = "guangzhou") -> list[POI]: ...

    @abstractmethod
    async def geocode(self, address: str,
                      city_code: str = "guangzhou") -> tuple[float, float] | None: ...

    @abstractmethod
    async def route(self, origin: tuple[float, float], dest: tuple[float, float],
                    transport: Transport) -> dict: ...

    @abstractmethod
    async def weather(self, city_code: str = "guangzhou") -> WeatherInfo: ...


class DemoProvider(MapProvider):
    """演示模式：内置数据集 + Haversine 估算 + 模拟天气，全功能可用。"""
    name = "demo"

    async def search_pois(self, keyword: str, limit: int = 20,
                          city_code: str = "guangzhou") -> list[POI]:
        kw = keyword.strip()
        pool = [p for p in POIS if p.city_code == _city(city_code).code]
        hits = [p for p in pool if not kw or kw in p.name or kw in p.categories
                or kw in p.district] or pool
        return hits[:limit]

    async def geocode(self, address: str,
                      city_code: str = "guangzhou") -> tuple[float, float] | None:
        for p in POIS:
            if address in p.name or p.name in address:
                return p.lat, p.lng
        return None

    async def route(self, origin, dest, transport):
        d = haversine_km(origin, dest)
        return {"distance_km": round(d, 2), "duration_min": travel_minutes(d, transport),
                "provider": "demo", "polyline": [list(origin), list(dest)]}

    async def weather(self, city_code: str = "guangzhou") -> WeatherInfo:
        return demo_weather(city_code=_city(city_code).code)


class AmapProvider(MapProvider):
    """高德 Web 服务 API（坐标 GCJ-02，与内部一致）。"""
    name = "amap"
    BASE = "https://restapi.amap.com/v3"

    def __init__(self, key: str):
        self.key = key

    async def _get(self, path: str, **params) -> dict:
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.get(f"{self.BASE}{path}", params={"key": self.key, **params})
            r.raise_for_status()
            return r.json()

    async def search_pois(self, keyword: str, limit: int = 20,
                          city_code: str = "guangzhou") -> list[POI]:
        city = _city(city_code)
        data = await self._get("/place/text", keywords=keyword or "景点",
                               city=city.name, offset=limit, extensions="all")
        out = []
        for i, p in enumerate(data.get("pois", [])):
            lng, lat = map(float, p["location"].split(","))
            biz = p.get("biz_ext") or {}
            out.append(POI(id=f"amap-{p.get('id', i)}", name=p["name"], lat=lat, lng=lng,
                           city=city.name, city_code=city.code,
                           ticket_currency=city.currency,
                           district=p.get("adname", ""), categories=[keyword or "景点"],
                           rating=float(biz.get("rating") or 4.5),
                           ticket=float(biz.get("cost") or 0),
                           description=p.get("address", ""), source="amap"))
        return out

    async def geocode(self, address: str, city_code: str = "guangzhou"):
        data = await self._get("/geocode/geo", address=address, city=_city(city_code).name)
        geos = data.get("geocodes") or []
        if not geos:
            return None
        lng, lat = map(float, geos[0]["location"].split(","))
        return lat, lng

    async def route(self, origin, dest, transport):
        path = {Transport.walk: "/direction/walking", Transport.driving: "/direction/driving",
                Transport.transit: "/direction/transit/integrated"}[transport]
        params = {"origin": f"{origin[1]},{origin[0]}", "destination": f"{dest[1]},{dest[0]}"}
        if transport is Transport.transit:
            params.update(city="广州", cityd="广州")  # 市内公交路线城市参数（跨城走城际库）
        data = await self._get(path, **params)
        route = (data.get("route") or {})
        paths = route.get("paths") or route.get("transits") or [{}]
        first = paths[0] if paths else {}
        return {"distance_km": round(float(first.get("distance", 0)) / 1000, 2),
                "duration_min": round(float(first.get("duration", 0)) / 60),
                "provider": "amap", "polyline": [list(origin), list(dest)]}

    async def weather(self, city_code: str = "guangzhou") -> WeatherInfo:
        city = _city(city_code)
        if not city.adcode:      # 港澳无高德 adcode，降级演示天气
            return demo_weather(city_code=city.code)
        data = await self._get("/weather/weatherInfo", city=city.adcode, extensions="base")
        lives = data.get("lives") or [{}]
        w = lives[0]
        temp = int(float(w.get("temperature", 25)))
        return WeatherInfo(city=city.name, condition=w.get("weather", "多云"), temp_low=temp - 3,
                           temp_high=temp + 3, wind=f"{w.get('winddirection','')}风 {w.get('windpower','')}级",
                           tip="数据来自高德天气", source="amap")


class BaiduProvider(MapProvider):
    """百度地图 Web 服务 API（坐标 BD-09，出入参转换）。"""
    name = "baidu"
    BASE = "https://api.map.baidu.com"

    def __init__(self, key: str):
        self.key = key

    async def _get(self, path: str, **params) -> dict:
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.get(f"{self.BASE}{path}",
                                 params={"ak": self.key, "output": "json", **params})
            r.raise_for_status()
            return r.json()

    async def search_pois(self, keyword: str, limit: int = 20,
                          city_code: str = "guangzhou") -> list[POI]:
        city = _city(city_code)
        data = await self._get("/place/v2/search", query=keyword or "景点",
                               region=city.name, page_size=limit, scope=2)
        out = []
        for i, p in enumerate(data.get("results", [])):
            loc = p.get("location") or {}
            lat, lng = bd09_to_gcj02(float(loc["lat"]), float(loc["lng"]))
            detail = p.get("detail_info") or {}
            out.append(POI(id=f"baidu-{p.get('uid', i)}", name=p["name"], lat=lat, lng=lng,
                           city=city.name, city_code=city.code,
                           ticket_currency=city.currency,
                           district=p.get("area", ""), categories=[keyword or "景点"],
                           rating=float(detail.get("overall_rating") or 4.5),
                           description=p.get("address", ""), source="baidu"))
        return out

    async def geocode(self, address: str, city_code: str = "guangzhou"):
        data = await self._get("/geocoding/v3/", address=address, city=_city(city_code).name)
        loc = (data.get("result") or {}).get("location")
        if not loc:
            return None
        return bd09_to_gcj02(float(loc["lat"]), float(loc["lng"]))

    async def route(self, origin, dest, transport):
        mode = {Transport.walk: "walking", Transport.driving: "driving",
                Transport.transit: "transit"}[transport]
        o = gcj02_to_bd09(*origin)
        d = gcj02_to_bd09(*dest)
        data = await self._get(f"/direction/v2/{mode}",
                               origin=f"{o[0]},{o[1]}", destination=f"{d[0]},{d[1]}")
        routes = (data.get("result") or {}).get("routes") or [{}]
        first = routes[0] if routes else {}
        return {"distance_km": round(float(first.get("distance", 0)) / 1000, 2),
                "duration_min": round(float(first.get("duration", 0)) / 60),
                "provider": "baidu", "polyline": [list(origin), list(dest)]}

    async def weather(self, city_code: str = "guangzhou") -> WeatherInfo:
        city = _city(city_code)
        if not city.adcode:
            return demo_weather(city_code=city.code)
        data = await self._get("/weather/v1/", district_id=city.adcode, data_type="all")
        now = (data.get("result") or {}).get("now") or {}
        temp = int(float(now.get("temp", 25)))
        return WeatherInfo(city=city.name, condition=now.get("text", "多云"), temp_low=temp - 3,
                           temp_high=temp + 3,
                           wind=f"{now.get('wind_dir','')} {now.get('wind_class','')}",
                           tip="数据来自百度天气", source="baidu")


def select_provider() -> tuple[MapProvider, str]:
    """按 MAP_PROVIDER 与 Key 可用性选择，返回 (provider, 降级说明)。"""
    want = os.getenv("MAP_PROVIDER", "auto").lower()
    amap_key, baidu_key = os.getenv("AMAP_API_KEY"), os.getenv("BAIDU_API_KEY")
    if want == "demo":
        return DemoProvider(), "MAP_PROVIDER=demo，强制演示模式"
    if want == "amap":
        return (AmapProvider(amap_key), "") if amap_key else (DemoProvider(), "指定高德但无 AMAP_API_KEY，降级演示")
    if want == "baidu":
        return (BaiduProvider(baidu_key), "") if baidu_key else (DemoProvider(), "指定百度但无 BAIDU_API_KEY，降级演示")
    if amap_key:
        return AmapProvider(amap_key), ""
    if baidu_key:
        return BaiduProvider(baidu_key), "无高德 Key，降级百度"
    return DemoProvider(), "无地图 Key，演示模式（内置数据）"


async def cross_validate(poi: POI) -> dict:
    """双源交叉验证：同一 POI 高德×百度坐标偏差 >200m 标存疑。无双 Key 时返回未启用。"""
    amap_key, baidu_key = os.getenv("AMAP_API_KEY"), os.getenv("BAIDU_API_KEY")
    if not (amap_key and baidu_key):
        return {"enabled": False, "suspect": False, "deviation_m": None,
                "note": "需同时配置高德与百度 Key 才启用双源验证"}
    try:
        a = await AmapProvider(amap_key).geocode(poi.name, poi.city_code)
        b = await BaiduProvider(baidu_key).geocode(poi.name, poi.city_code)
    except Exception as exc:  # 网络/配额异常不阻断行程
        return {"enabled": True, "suspect": False, "deviation_m": None, "note": f"验证失败: {exc}"}
    if not a or not b:
        return {"enabled": True, "suspect": True, "deviation_m": None, "note": "某一源未找到该 POI"}
    dev = haversine_km(a, b) * 1000
    return {"enabled": True, "suspect": dev > 200, "deviation_m": round(dev),
            "note": "双源坐标偏差>200m，存疑" if dev > 200 else "双源坐标一致"}
