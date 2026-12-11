"""测试：规划引擎 / 坐标转换 / 服务商降级 / 主题 / 天气 / 拥挤 / 分享 / CLI / MCP。"""
import os
from datetime import date

import pytest

from app.agent_tools import tool_get_weather, tool_plan_trip, tool_search_pois
from app.cli import main as cli_main, render_markdown
from app.coords import (bd09_to_gcj02, convert, gcj02_to_bd09, gcj02_to_wgs84,
                        out_of_china, wgs84_to_gcj02)
from app.crowd import crowd_level, crowd_score
from app.data import POIS
from app.events import events_for_month
from app.food import RESTAURANTS, nearest_restaurant
from app.llm import rule_parse
from app.mcp_server import handle
from app.models import Preferences, Rhythm, Transport, WeatherInfo
from app.planner import (cluster_by_day, demo_weather, haversine_km, nearest_neighbor,
                         order_day, plan_trip, route_length, select_pois, two_opt)
from app.providers import DemoProvider, select_provider
from app.share import decode_share, encode_share
from app.themes import THEMES, THEME_MAP

START = (23.1187, 113.3216)

# ---------- 数据集 ----------
def test_dataset_size():
    assert len(POIS) >= 90 and len(RESTAURANTS) >= 30  # 种子兜底集（正式数据实时采集）

def test_poi_fields_complete():
    for p in POIS:  # 大湾区范围：21.5-23.8N, 111.5-115.0E
        assert p.name_en and p.metro and 21.5 < p.lat < 23.8 and 111.5 < p.lng < 115.0
        assert p.city and p.city_code

def test_themes_eight():
    assert len(THEMES) == 15  # 广州 8 + 大湾区 7
    ids = {p.id for p in POIS}
    for t in THEMES:
        assert set(t.poi_ids) <= ids

# ---------- 规划引擎 ----------
def test_select_respects_capacity():
    chosen = select_pois(POIS, Preferences(days=2, rhythm=Rhythm.normal))
    assert len(chosen) == 8

def test_select_interest_boost():
    chosen = select_pois(POIS, Preferences(days=1, interests=["美食"]))
    assert any("美食" in p.categories for p in chosen)

def test_select_budget_ticket_cap():
    chosen = select_pois(POIS, Preferences(days=2, budget=600))
    assert sum(p.ticket for p in chosen) <= 600 * 0.45 + 200

def test_cluster_balanced():
    groups = cluster_by_day(POIS[:12], 3)
    assert sum(len(g) for g in groups) == 12
    assert max(len(g) for g in groups) - min(len(g) for g in groups) <= 2

def test_two_opt_not_worse():
    sample = POIS[:8]
    nn = nearest_neighbor(sample, START)
    opt = two_opt(nn, START)
    assert route_length(opt, START) <= route_length(nn, START) + 1e-9
    assert {p.id for p in opt} == {p.id for p in sample}

def test_order_day_permutation():
    order = order_day(POIS[:6], START)
    assert sorted(p.id for p in order) == sorted(p.id for p in POIS[:6])

def test_plan_trip_structure():
    days, budget = plan_trip(POIS, Preferences(days=3, budget=2000))
    assert len(days) == 3
    for d in days:
        assert d.pois and d.timeline and len(d.polyline) == len(d.pois) + 1
    assert budget.total == pytest.approx(budget.tickets + budget.transport + budget.intercity + budget.meals, abs=0.2)

def test_timeline_has_meal_and_restaurant():
    days, _ = plan_trip(POIS, Preferences(days=1, rhythm=Rhythm.intense))
    meals = [i for i in days[0].timeline if i.kind == "meal"]
    assert meals and "·" in meals[0].title  # 插入了真实餐厅名

def test_timeline_crowd_annotated():
    days, _ = plan_trip(POIS, Preferences(days=1))
    assert all(i.crowd in ("低", "中", "高", "极高")
               for i in days[0].timeline if i.kind == "poi")

def test_haversine_known():
    # 花城广场 → 广州塔约 1.4 km
    d = haversine_km(START, (23.1065, 113.3245))
    assert 1.0 < d < 1.8

# ---------- 天气感知 ----------
def test_rain_prefers_indoor():
    rain = WeatherInfo(condition="大雨", temp_low=20, temp_high=24)
    chosen = select_pois(POIS, Preferences(days=1), weather=rain)
    sunny = select_pois(POIS, Preferences(days=1),
                        weather=WeatherInfo(condition="晴", temp_low=20, temp_high=28))
    assert sum(p.indoor for p in chosen) >= sum(p.indoor for p in sunny)

def test_demo_weather_deterministic():
    assert demo_weather(date(2026, 12, 12)) == demo_weather(date(2026, 12, 12))

# ---------- 拥挤度 ----------
def test_crowd_weekend_higher():
    poi = POIS[0]
    sat, wed = date(2026, 12, 12), date(2026, 12, 9)  # 周六 vs 周三
    assert crowd_score(poi, 11, sat) > crowd_score(poi, 11, wed)

def test_crowd_level_values():
    assert crowd_level(POIS[0], 11, date(2026, 10, 1)) in ("高", "极高")

# ---------- LLM 兜底解析 ----------
def test_rule_parse_full():
    p = rule_parse("带孩子玩3天，预算1500，喜欢美食和夜景，不要太赶，从广州南站出发")
    assert p.days == 3 and p.budget == 1500 and p.companions == "亲子"
    assert "美食" in p.interests and p.rhythm is Rhythm.relaxed
    assert p.start_point == "广州南站"

def test_rule_parse_blitz_driving():
    p = rule_parse("特种兵一日游，自驾打卡地标")
    assert p.rhythm is Rhythm.intense and p.transport is Transport.driving

def test_rule_parse_empty_defaults():
    p = rule_parse("")
    assert p.days == 2 and p.transport is Transport.transit

# ---------- 分享编码 ----------
def test_share_roundtrip():
    prefs = Preferences(days=4, budget=3000, interests=["历史", "美食"])
    assert decode_share(encode_share(prefs)) == prefs

# ---------- 坐标转换 ----------
def test_wgs_gcj_roundtrip():
    lat, lng = 23.1065, 113.3245  # 广州塔附近
    g = wgs84_to_gcj02(lat, lng)
    assert abs(g[0] - lat) > 1e-4  # 确有偏移
    back = gcj02_to_wgs84(*g)
    assert abs(back[0] - lat) < 1e-6 and abs(back[1] - lng) < 1e-6

def test_gcj_bd_roundtrip():
    lat, lng = 23.1065, 113.3245
    bd = gcj02_to_bd09(lat, lng)
    assert bd[0] > lat and bd[1] > lng  # BD-09 固定正偏移
    back = bd09_to_gcj02(*bd)
    assert abs(back[0] - lat) < 1e-4 and abs(back[1] - lng) < 1e-4

def test_canton_tower_three_systems():
    # 广州塔 WGS-84 近似 (23.1065,113.3245)：GCJ-02/BD-09 应落在已知量级偏移内
    wgs = (23.1065, 113.3245)
    gcj = convert(*wgs, "wgs84", "gcj02")
    bd = convert(*wgs, "wgs84", "bd09")
    assert 0.001 < abs(gcj[0] - wgs[0]) < 0.005   # 广州纬度偏移为负向
    assert 0.001 < abs(bd[0] - wgs[0]) < 0.012
    assert convert(*bd, "bd09", "wgs84")[0] == pytest.approx(wgs[0], abs=1e-4)

def test_out_of_china_passthrough():
    assert out_of_china(51.5, -0.12)  # 伦敦
    assert wgs84_to_gcj02(51.5, -0.12) == (51.5, -0.12)

def test_convert_same_and_invalid():
    assert convert(23.1, 113.3, "gcj02", "gcj02") == (23.1, 113.3)
    with pytest.raises(ValueError):
        convert(23.1, 113.3, "gcj02", "mars")

# ---------- 服务商降级 ----------
def test_provider_demo_fallback(monkeypatch):
    monkeypatch.delenv("AMAP_API_KEY", raising=False)
    monkeypatch.delenv("BAIDU_API_KEY", raising=False)
    monkeypatch.setenv("MAP_PROVIDER", "auto")
    provider, note = select_provider()
    assert isinstance(provider, DemoProvider) and "演示" in note

def test_provider_baidu_fallback(monkeypatch):
    monkeypatch.delenv("AMAP_API_KEY", raising=False)
    monkeypatch.setenv("BAIDU_API_KEY", "test-key")
    monkeypatch.setenv("MAP_PROVIDER", "auto")
    provider, note = select_provider()
    assert provider.name == "baidu" and "降级百度" in note

def test_provider_forced_missing_key(monkeypatch):
    monkeypatch.delenv("AMAP_API_KEY", raising=False)
    monkeypatch.setenv("MAP_PROVIDER", "amap")
    provider, note = select_provider()
    assert provider.name == "demo" and "降级演示" in note

# ---------- 美食 / 活动 / 主题生成 ----------
def test_nearest_restaurant():
    r = nearest_restaurant(23.1166, 113.2388, city_code="guangzhou")  # 上下九
    assert r.city_code == "guangzhou"

def test_events_calendar():
    assert any("广交会" in e for e in events_for_month(4))
    assert any("花市" in e for e in events_for_month(1))

def test_theme_plan():
    plan = tool_plan_trip(theme_id="morning-tea")
    names = [p["name"] for d in plan["days"] for p in d["pois"]]
    assert any(n in names for n in ("荔枝湾涌", "永庆坊", "上下九步行街", "陈家祠"))

# ---------- Agent 工具 / MCP / CLI ----------
def test_tool_search_and_weather():
    assert tool_search_pois("广州塔")["pois"]
    assert tool_get_weather()["weather"]["city"] == "广州"

def test_mcp_initialize_and_list():
    r = handle({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
    assert r["result"]["serverInfo"]["name"] == "guangzhou-smart-travel"
    r = handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    assert {t["name"] for t in r["result"]["tools"]} == {"list_cities", "plan_trip", "search_pois", "get_weather", "refresh_city", "data_status"}

def test_mcp_call_plan():
    r = handle({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                "params": {"name": "plan_trip", "arguments": {"days": 1, "interests": ["美食"]}}})
    assert r["result"]["isError"] is False
    assert "days" in r["result"]["content"][0]["text"]

def test_mcp_unknown_tool():
    r = handle({"jsonrpc": "2.0", "id": 4, "method": "tools/call",
                "params": {"name": "nope", "arguments": {}}})
    assert "error" in r

def test_cli_plan_markdown(capsys):
    assert cli_main(["plan", "--days", "2", "--interests", "美食,历史"]) == 0
    out = capsys.readouterr().out
    assert "大湾区智能旅游行程" in out and "预算合计" in out

def test_cli_themes(capsys):
    assert cli_main(["themes"]) == 0
    assert "morning-tea" in capsys.readouterr().out

def test_render_markdown():
    md = render_markdown(tool_plan_trip(days=1))
    assert md.startswith("# 大湾区智能旅游行程")
