"""FastAPI 主服务：REST API + 静态前端 + PWA。

启动：uvicorn app.main:app --reload --port 8000
无任何 Key 时自动演示模式（内置 43 景点 + 24 餐厅 + 模拟天气），全功能可用。
"""
from __future__ import annotations

import os
from datetime import date
from pathlib import Path

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .data import ALL_INTERESTS, POIS
from .events import EVENTS, events_for_month
from .food import RESTAURANTS
from .llm import llm_enabled, llm_narrative, llm_parse, rule_parse, template_narrative
from .models import HealthResponse, PlanRequest, PlanResponse, Preferences
from .planner import demo_weather, plan_trip
from .providers import cross_validate, select_provider
from .share import decode_share, encode_share
from .themes import THEMES, THEME_MAP

app = FastAPI(title="广州智能旅游路线推荐系统", version="1.0.0",
              description="大模型 + 高德/百度双地图 API 的广州智能旅游路线推荐")
STATIC = Path(__file__).parent / "static"


@app.get("/api/health", response_model=HealthResponse)
async def health():
    provider, note = select_provider()
    return HealthResponse(
        mode="demo" if provider.name == "demo" else "live",
        amap_enabled=bool(os.getenv("AMAP_API_KEY")),
        baidu_enabled=bool(os.getenv("BAIDU_API_KEY")),
        provider=provider.name, provider_fallback=note,
        llm_enabled=llm_enabled(), poi_count=len(POIS))


@app.get("/api/pois")
async def pois(keyword: str = "", limit: int = Query(50, le=100)):
    provider, note = select_provider()
    try:
        result = await provider.search_pois(keyword, limit)
    except Exception:
        result = [p for p in POIS if not keyword or keyword in p.name][:limit]
        note = "地图 API 调用失败，降级内置数据集"
    return {"provider": provider.name, "note": note, "interests": ALL_INTERESTS,
            "pois": [p.model_dump() for p in result]}


@app.get("/api/weather")
async def weather():
    provider, note = select_provider()
    try:
        w = await provider.weather()
    except Exception:
        w, note = demo_weather(), "天气 API 失败，降级模拟天气"
    return {"provider": provider.name, "note": note, "weather": w.model_dump()}


@app.get("/api/themes")
async def themes():
    return {"themes": [t.model_dump(mode="json") for t in THEMES]}


@app.get("/api/foods")
async def foods():
    return {"foods": [r.model_dump() for r in RESTAURANTS]}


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
        notes.append(f"已套用主题路线：{theme.name}")
    if req.days: prefs.days = req.days
    if req.budget is not None: prefs.budget = req.budget
    if req.interests: prefs.interests = req.interests
    if req.rhythm: prefs.rhythm = req.rhythm
    if req.transport: prefs.transport = req.transport
    if req.companions: prefs.companions = req.companions

    # 2) 天气（真实/模拟）驱动天气感知调整
    try:
        weather_info = await provider.weather()
    except Exception:
        weather_info = demo_weather()
        notes.append("天气 API 失败，降级模拟天气")
    if any(w in weather_info.condition for w in ("雨", "雷")):
        notes.append("雨天模式：已优先室内景点，户外景点降权")
    if weather_info.temp_high >= 35:
        notes.append("酷暑模式：已避开长时户外景点，正午建议室内/午休")

    # 3) 景点池：真实模式尝试地图 POI，失败/不足降级内置数据集
    pool = list(POIS)
    if provider.name != "demo":
        try:
            fetched = await provider.search_pois(
                prefs.interests[0] if prefs.interests else "景点", 40)
            if len(fetched) >= 10:
                pool = fetched
                notes.append(f"景点来自{provider.name} POI 搜索（{len(fetched)} 个）")
        except Exception:
            notes.append("地图 POI 搜索失败，降级内置数据集")

    # 4) 友好筛选
    if req.accessible_only: pool = [p for p in pool if p.accessible]
    if req.stroller_only: pool = [p for p in pool if p.stroller_friendly]
    if req.pet_only: pool = [p for p in pool if p.pet_friendly]
    if len(pool) < prefs.days:
        pool = list(POIS)
        notes.append("筛选后景点不足，已放宽筛选")

    travel_date = date.fromisoformat(req.travel_date) if req.travel_date else date.today()
    day_plans, budget = plan_trip(
        pool, prefs, req.start_time, weather=weather_info,
        theme_ids=set(theme.poi_ids) if theme else None, travel_date=travel_date)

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
        events=events_for_month(travel_date.month))


@app.get("/")
async def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
