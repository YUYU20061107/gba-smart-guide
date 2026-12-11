"""Agent 原生工具函数：供 MCP server / CLI / API 共用，纯同步可测。"""
from __future__ import annotations
import asyncio
from datetime import date
from .data import POIS
from .events import events_for_month
from .llm import rule_parse, template_narrative
from .models import Preferences, Rhythm, Transport
from .planner import demo_weather, plan_trip
from .providers import select_provider
from .themes import THEME_MAP

def tool_plan_trip(query: str = "", days: int | None = None, budget: float | None = None,
                   interests: list[str] | None = None, rhythm: str | None = None,
                   transport: str | None = None, theme_id: str | None = None) -> dict:
    prefs = rule_parse(query) if query else Preferences()
    theme = THEME_MAP.get(theme_id or "")
    if theme:
        prefs.days, prefs.interests, prefs.rhythm = theme.days, theme.interests, theme.rhythm
    if days: prefs.days = days
    if budget: prefs.budget = budget
    if interests: prefs.interests = interests
    if rhythm: prefs.rhythm = Rhythm(rhythm)
    if transport: prefs.transport = Transport(transport)
    weather = demo_weather()
    day_plans, budget_out = plan_trip(POIS, prefs, weather=weather,
                                      theme_ids=set(theme.poi_ids) if theme else None)
    return {"preferences": prefs.model_dump(mode="json"),
            "days": [d.model_dump(mode="json") for d in day_plans],
            "budget": budget_out.model_dump(mode="json"),
            "weather": weather.model_dump(mode="json"),
            "narrative": template_narrative(prefs, day_plans),
            "events": events_for_month(date.today().month)}

def tool_search_pois(keyword: str = "", limit: int = 20) -> dict:
    provider, note = select_provider()
    pois = asyncio.run(provider.search_pois(keyword, limit))
    return {"provider": provider.name, "note": note,
            "pois": [p.model_dump(mode="json") for p in pois]}

def tool_get_weather() -> dict:
    provider, note = select_provider()
    try:
        w = asyncio.run(provider.weather())
    except Exception:
        w = demo_weather()
    return {"provider": provider.name, "note": note, "weather": w.model_dump(mode="json")}
