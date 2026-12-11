"""FastAPI 主服务：REST API + 静态前端 + PWA。

启动：uvicorn app.main:app --reload --port 8000
数据层实时采集：高德/百度 API（自备 Key）或 OpenStreetMap Overpass（免费默认源）
→ SQLite 缓存（TTL）→ 种子兜底；无 Key 且无外网时自动降级种子数据，全功能可用。
"""
from __future__ import annotations

import os
from datetime import date
from pathlib import Path

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .agent_tools import tool_list_cities
from .cities import resolve_cities, resolve_city, special_tips
from .data import ALL_INTERESTS, POIS
from .datalayer import data_status, get_city_data, get_pois, get_restaurants, refresh_city
from .events import EVENTS, events_for_month
from .food import RESTAURANTS
from .llm import llm_enabled, llm_narrative, llm_parse, rule_parse, template_narrative
from .models import HealthResponse, PlanRequest, PlanResponse, Preferences
from .planner import demo_weather, plan_trip
from .providers import cross_validate, select_provider
from .share import decode_share, encode_share
from .themes import THEMES, THEME_MAP

app = FastAPI(title="大湾区智能旅行推荐系统", version="2.0.0",
              description="大模型 + 高德/百度双地图 API 的粤港澳大湾区 9+2 智能旅行推荐")
STATIC = Path(__file__).parent / "static"


@app.get("/api/health", response_model=HealthResponse)
async def health():
    provider, note = select_provider()
    return HealthResponse(
        mode="demo" if provider.name == "demo" else "live",
        amap_enabled=bool(os.getenv("AMAP_API_KEY")),
        baidu_enabled=bool(os.getenv("BAIDU_API_KEY")),
        provider=provider.name, provider_fallback=note,
        llm_enabled=llm_enabled(), poi_count=len(POIS),
        city_count=11, restaurant_count=len(RESTAURANTS))


@app.get("/api/cities")
async def cities():
    return tool_list_cities()


@app.get("/api/pois")
async def pois(keyword: str = "", limit: int = Query(50, le=200), city: str = "guangzhou"):
    """按城市取景点：缓存新鲜读缓存，过期/miss 实时抓取回填，失败降级种子。"""
    code = resolve_city(city) or "guangzhou"
    result = get_city_data(code, "poi")
    items = [p for p in result["items"]
             if not keyword or keyword in p.name or keyword in p.categories][:limit]
    return {"provider": result["source"], "state": result["state"],
            "fetched_at": result["fetched_at"], "note": result["note"], "city": code,
            "interests": ALL_INTERESTS,
            "pois": [p.model_dump() for p in items]}


@app.post("/api/refresh")
async def refresh(city: str = "guangzhou"):
    """手动刷新某城数据：绕过 TTL 实时抓取（高德/百度或 Overpass）并回填缓存。"""
    return refresh_city(resolve_city(city) or "guangzhou")


@app.get("/api/data-status")
async def data_status_endpoint():
    """各城数据来源、条数、更新时间与新鲜度（live/cache/seed 三态）。"""
    return data_status()


@app.get("/api/weather")
async def weather(city: str = "guangzhou"):
    provider, note = select_provider()
    code = resolve_city(city) or "guangzhou"
    try:
        w = await provider.weather(code)
    except Exception:
        w, note = demo_weather(city_code=code), "天气 API 失败，降级模拟天气"
    return {"provider": provider.name, "note": note, "weather": w.model_dump()}


@app.get("/api/themes")
async def themes():
    return {"themes": [t.model_dump(mode="json") for t in THEMES]}


@app.get("/api/foods")
async def foods(city: str = ""):
    code = resolve_city(city) if city else None
    if code:
        result = get_city_data(code, "restaurant")
        return {"city": code, "state": result["state"], "source": result["source"],
                "fetched_at": result["fetched_at"],
                "foods": [r.model_dump() for r in result["items"]]}
    return {"city": "all", "foods": [r.model_dump() for r in RESTAURANTS]}


@app.get("/api/events")
async def events(month: int | None = None):
    if month:
        return {"month": month, "events": events_for_month(month)}
    return {"calendar": [{"month": m, "name": n, "name_en": e} for m, n, e in EVENTS]}


@app.get("/api/share/decode")
async def share_decode(code: str):
    return {"preferences": decode_share(code).model_dump(mode="json")}


@app.post("/api/plan", response_model=PlanResponse)
async def plan(req: PlanRequest):
    provider, note = select_provider()
    notes = [note] if note else []

    # 1) 偏好解析：大模型优先，规则兜底；显式参数覆盖
    prefs: Preferences | None = await llm_parse(req.query) if req.query else None
    llm_used = prefs is not None
    if prefs is None:
        prefs = rule_parse(req.query)
    theme = THEME_MAP.get(req.theme_id or "")
    if theme:
        prefs.days, prefs.interests, prefs.rhythm = theme.days, theme.interests, theme.rhythm
        prefs.cities = list(theme.cities)
        notes.append(f"已套用主题路线：{theme.name}")
    if req.cities:
        prefs.cities = resolve_cities(req.cities)
    elif req.city:
        prefs.cities = resolve_cities([req.city])
    if prefs.days < len(prefs.cities):
        notes.append(f"天数少于城市数，本次只安排前 {prefs.days} 个城市，"
                     "建议增加天数或减少城市")
    if req.days: prefs.days = req.days
    if req.budget is not None: prefs.budget = req.budget
    if req.interests: prefs.interests = req.interests
    if req.rhythm: prefs.rhythm = req.rhythm
    if req.transport: prefs.transport = req.transport
    if req.companions: prefs.companions = req.companions

    # 2) 天气（真实/模拟）驱动天气感知调整
    try:
        weather_info = await provider.weather(prefs.cities[0])
    except Exception:
        weather_info = demo_weather(city_code=prefs.cities[0])
        notes.append("天气 API 失败，降级模拟天气")
    if any(w in weather_info.condition for w in ("雨", "雷")):
        notes.append("雨天模式：已优先室内景点，户外景点降权")
    if weather_info.temp_high >= 35:
        notes.append("酷暑模式：已避开长时户外景点，正午建议室内/午休")

    # 3) 景点池经数据层：实时抓取 → 缓存 → 种子（每城独立降级并标注来源）
    pool, data_sources = get_pois(prefs.cities)
    restaurants = get_restaurants(prefs.cities)
    for code, src in data_sources.items():
        notes.append(f"{code} 数据：{src['state']}（{src['note']}）")

    # 4) 友好筛选
    if req.accessible_only: pool = [p for p in pool if p.accessible]
    if req.stroller_only: pool = [p for p in pool if p.stroller_friendly]
    if req.pet_only: pool = [p for p in pool if p.pet_friendly]
    if len(pool) < prefs.days:
        pool = [p for p in POIS if p.city_code in prefs.cities]
        notes.append("筛选后景点不足，已放宽筛选")

    travel_date = date.fromisoformat(req.travel_date) if req.travel_date else date.today()
    day_plans, budget = plan_trip(
        pool, prefs, req.start_time, weather=weather_info,
        theme_ids=set(theme.poi_ids) if theme else None, travel_date=travel_date,
        restaurants=restaurants)

    # 5) 双源交叉验证（可选）：存疑坐标在时间轴卡片提示
    if req.cross_validate:
        for day in day_plans:
            for poi in day.pois:
                result = await cross_validate(poi)
                if result["suspect"]:
                    for item in day.timeline:
                        if item.poi_id == poi.id:
                            item.warning = (item.warning + "；" if item.warning else "") + \
                                f"双源坐标存疑（{result['note']}）"
        notes.append("已开启高德×百度双源交叉验证（偏差>200m 标存疑）")

    narrative = await llm_narrative(prefs, day_plans) or template_narrative(prefs, day_plans)
    return PlanResponse(
        preferences=prefs, days=day_plans, budget=budget, weather=weather_info,
        narrative=narrative, mode="demo" if provider.name == "demo" else "live",
        llm_used=llm_used, notes=notes, provider=provider.name,
        events=events_for_month(travel_date.month),
        cities=list(dict.fromkeys(d.city for d in day_plans)),
        tips=special_tips(prefs.cities), data_sources=data_sources)


@app.get("/")
async def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
