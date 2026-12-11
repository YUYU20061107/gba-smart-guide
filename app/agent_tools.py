"""Agent 原生工具函数：供 MCP server / CLI / API 共用，纯同步可测。"""
from __future__ import annotations
import asyncio
from datetime import date
from .cities import CITIES, resolve_cities, resolve_city, special_tips
from .data import pois_of_city
from .datalayer import data_status, get_pois, get_restaurants, refresh_city
from .events import events_for_month
from .food import restaurants_of_city
from .llm import rule_parse, template_narrative
from .models import Preferences, Rhythm, Transport
from .planner import demo_weather, plan_trip
from .providers import select_provider
from .themes import THEME_MAP


def tool_list_cities() -> dict:
    """大湾区 9+2 城市清单：景点/餐厅数、货币、枢纽、是否需证件。"""
    cities = []
    for c in CITIES:
        item = c.model_dump(mode="json")
        item["poi_count"] = len(pois_of_city(c.code))
        item["restaurant_count"] = len(restaurants_of_city(c.code))
        cities.append(item)
    return {"cities": cities, "default": "guangzhou"}


def tool_plan_trip(query: str = "", days: int | None = None, budget: float | None = None,
                   interests: list[str] | None = None, rhythm: str | None = None,
                   transport: str | None = None, theme_id: str | None = None,
                   city: str | None = None, cities: list[str] | None = None) -> dict:
    prefs = rule_parse(query) if query else Preferences()
    theme = THEME_MAP.get(theme_id or "")
    if theme:
        prefs.days, prefs.interests, prefs.rhythm = theme.days, theme.interests, theme.rhythm
        prefs.cities = list(theme.cities)
    if cities:
        prefs.cities = resolve_cities(cities)
    elif city:
        prefs.cities = resolve_cities([city])
    if days: prefs.days = days
    if budget: prefs.budget = budget
    if interests: prefs.interests = interests
    if rhythm: prefs.rhythm = Rhythm(rhythm)
    if transport: prefs.transport = Transport(transport)
    weather = demo_weather(city_code=prefs.cities[0])
    pool, sources = get_pois(prefs.cities)
    restaurants = get_restaurants(prefs.cities)
    day_plans, budget_out = plan_trip(pool, prefs, weather=weather,
                                      theme_ids=set(theme.poi_ids) if theme else None,
                                      restaurants=restaurants)
    return {"preferences": prefs.model_dump(mode="json"),
            "cities": list(dict.fromkeys(d.city for d in day_plans)),
            "tips": special_tips(prefs.cities),
            "data_sources": sources,
            "days": [d.model_dump(mode="json") for d in day_plans],
            "budget": budget_out.model_dump(mode="json"),
            "weather": weather.model_dump(mode="json"),
            "narrative": template_narrative(prefs, day_plans),
            "events": events_for_month(date.today().month)}


def tool_search_pois(keyword: str = "", limit: int = 20, city: str = "guangzhou") -> dict:
    provider, note = select_provider()
    code = resolve_city(city) or "guangzhou"
    pois = asyncio.run(provider.search_pois(keyword, limit, code))
    return {"provider": provider.name, "note": note, "city": code,
            "pois": [p.model_dump(mode="json") for p in pois]}


def tool_get_weather(city: str = "guangzhou") -> dict:
    provider, note = select_provider()
    code = resolve_city(city) or "guangzhou"
    try:
        w = asyncio.run(provider.weather(code))
    except Exception:
        w = demo_weather(city_code=code)
    return {"provider": provider.name, "note": note, "weather": w.model_dump(mode="json")}


def tool_refresh_city(city: str = "guangzhou") -> dict:
    """手动刷新某城数据（实时抓取并回填缓存）。"""
    return refresh_city(resolve_city(city) or "guangzhou")


def tool_data_status() -> dict:
    """各城数据来源、条数、更新时间。"""
    return data_status()
