"""v2.0 大湾区专项测试：11 城数据完整性 / 跨城规划 / 城际库 / 主题 / 港澳提示 / API / MCP。"""
import pytest
from fastapi.testclient import TestClient

from app.agent_tools import tool_list_cities, tool_plan_trip
from app.cities import CITIES, CITY_MAP, resolve_cities, special_tips
from app.data import POIS, pois_of_city
from app.food import RESTAURANTS, restaurants_of_city
from app.intercity import intercity_leg, leg_total_minutes
from app.llm import rule_parse
from app.main import app
from app.mcp_server import handle
from app.models import Preferences
from app.planner import allocate_days, plan_trip, ticket_cny
from app.themes import GBA_THEMES, THEMES

client = TestClient(app)


# ---------- 城市注册表与数据完整性 ----------
def test_eleven_cities_registered():
    assert [c.code for c in CITIES] == [
        "guangzhou", "shenzhen", "zhuhai", "foshan", "huizhou", "dongguan",
        "zhongshan", "jiangmen", "zhaoqing", "hongkong", "macau"]
    assert CITY_MAP["hongkong"].currency == "HKD" and CITY_MAP["hongkong"].special
    assert CITY_MAP["macau"].currency == "MOP" and CITY_MAP["macau"].special


def test_each_city_poi_and_restaurant_counts():
    for c in CITIES:
        assert len(pois_of_city(c.code)) >= 8, c.name  # 种子兜底每城少量代表
        assert len(restaurants_of_city(c.code)) >= 3, c.name


def test_poi_ids_unique_and_fields():
    ids = [p.id for p in POIS]
    assert len(ids) == len(set(ids))
    for p in POIS:
        assert p.city == CITY_MAP[p.city_code].name
        assert p.rating >= 4.0 and p.duration_min > 0 and p.open_hours and p.description
        assert p.ticket_currency == CITY_MAP[p.city_code].currency


def test_restaurant_ids_unique_and_currency():
    ids = [r.id for r in RESTAURANTS]
    assert len(ids) == len(set(ids))
    for r in RESTAURANTS:
        assert r.currency == CITY_MAP[r.city_code].currency
        assert r.signature and r.avg_price > 0


def test_resolve_cities_names_and_fallback():
    assert resolve_cities(["深圳", "zhuhai", "香港"]) == ["shenzhen", "zhuhai", "hongkong"]
    assert resolve_cities(["不存在的城市"]) == ["guangzhou"]
    assert resolve_cities([]) == ["guangzhou"]


# ---------- 城际交通库 ----------
def test_intercity_known_routes():
    leg = intercity_leg("guangzhou", "shenzhen")
    assert leg.mode == "高铁" and leg.duration_min == 36
    assert "广州南" in leg.from_station and "深圳北" in leg.to_station
    leg = intercity_leg("zhuhai", "hongkong")
    assert "港珠澳大桥" in leg.mode and leg.duration_min == 45
    leg = intercity_leg("macau", "hongkong")  # 反向自动对调枢纽
    assert "澳门" in leg.from_station and "香港" in leg.to_station


def test_intercity_fallback_estimate():
    leg = intercity_leg("zhaoqing", "huizhou")  # 未收录城对
    assert leg.duration_min > 0 and leg.cost > 0 and "估算" in leg.note


def test_border_buffer_longer():
    hk = intercity_leg("shenzhen", "hongkong")
    fs = intercity_leg("guangzhou", "foshan")
    assert leg_total_minutes(hk, "hongkong") - hk.duration_min == 60
    assert leg_total_minutes(fs, "foshan") - fs.duration_min == 40


# ---------- 跨城规划 ----------
def test_allocate_days():
    assert allocate_days(["guangzhou", "shenzhen", "zhuhai"], 4, POIS) == [
        ("guangzhou", 2), ("shenzhen", 1), ("zhuhai", 1)]
    assert allocate_days(["guangzhou", "shenzhen", "zhuhai"], 2, POIS) == [
        ("guangzhou", 1), ("shenzhen", 1)]


def test_multi_city_plan_guangshenzhu():
    prefs = Preferences(days=4, budget=3000, cities=["guangzhou", "shenzhen", "zhuhai"])
    days, budget = plan_trip(POIS, prefs)
    assert [d.city for d in days] == ["广州", "广州", "深圳", "珠海"]
    assert days[0].intercity is None and days[1].intercity is None
    assert days[2].intercity.mode == "高铁" and days[3].intercity is not None
    for d in days:  # 每日景点只属于当日城市
        assert all(p.city_code == d.city_code for p in d.pois)
    kinds = [i.kind for i in days[2].timeline]
    assert kinds[0] == "intercity"  # 跨城段在时间轴开头预留
    assert budget.intercity == pytest.approx(
        days[2].intercity.cost + days[3].intercity.cost)
    assert budget.total == pytest.approx(
        budget.tickets + budget.transport + budget.intercity + budget.meals, abs=0.2)


def test_single_city_default_unchanged():
    days, budget = plan_trip(POIS, Preferences(days=2))
    assert all(d.city == "广州" and d.intercity is None for d in days)
    assert budget.intercity == 0


def test_hk_macau_currency_conversion_and_tips():
    prefs = Preferences(days=3, cities=["hongkong", "macau"])
    days, budget = plan_trip(POIS, prefs)
    assert [d.city for d in days] == ["香港", "香港", "澳门"] or \
           [d.city for d in days] == ["香港", "澳门", "澳门"]
    hk_poi = next(p for d in days for p in d.pois if p.ticket_currency == "HKD" and p.ticket)
    assert ticket_cny(hk_poi) == pytest.approx(hk_poi.ticket * 0.92, abs=0.1)
    tips = special_tips(["hongkong", "macau"])
    assert any("通行证" in t and "签注" in t for t in tips)
    assert any("港币" in t for t in tips) and any("澳门币" in t for t in tips)
    assert special_tips(["guangzhou"]) == []


def test_meals_stay_in_city():
    prefs = Preferences(days=2, cities=["shenzhen", "macau"])
    days, _ = plan_trip(POIS, prefs)
    sz_names = {r.name for r in restaurants_of_city("shenzhen")}
    mo_names = {r.name for r in restaurants_of_city("macau")}
    for d in days:
        for item in d.timeline:
            if item.kind == "meal":
                pool = sz_names if d.city_code == "shenzhen" else mo_names
                assert item.title.split("· ")[1] in pool


# ---------- 主题路线 ----------
def test_gba_themes_at_least_six():
    assert len(GBA_THEMES) >= 6
    ids = {p.id for p in POIS}
    for t in GBA_THEMES:
        assert len(t.cities) >= 2 and set(t.poi_ids) <= ids
        assert t.days >= len(t.cities)


def test_gba_theme_plan():
    plan = tool_plan_trip(theme_id="gba-classic")
    assert plan["cities"] == ["广州", "深圳", "珠海", "香港", "澳门"]
    assert any("通行证" in t for t in plan["tips"])
    assert plan["budget"]["intercity"] > 0


# ---------- 自然语言城市解析 ----------
def test_rule_parse_cities():
    assert rule_parse("广深珠玩4天").cities == ["guangzhou", "shenzhen", "zhuhai"]
    assert rule_parse("去香港澳门3天").cities == ["hongkong", "macau"]
    assert rule_parse("深圳珠海两日游").cities == ["shenzhen", "zhuhai"]
    assert rule_parse("大湾区6天").cities == [
        "guangzhou", "shenzhen", "zhuhai", "hongkong", "macau"]
    assert rule_parse("带孩子玩2天").cities == ["guangzhou"]


# ---------- API / MCP / 工具 ----------
def test_api_cities_and_plan():
    r = client.get("/api/cities").json()
    assert len(r["cities"]) == 11 and r["default"] == "guangzhou"
    assert all(c["poi_count"] >= 8 for c in r["cities"])
    r = client.post("/api/plan", json={
        "cities": ["广州", "深圳", "珠海"], "days": 4, "budget": 3000}).json()
    assert r["cities"] == ["广州", "深圳", "珠海"]
    assert r["budget"]["intercity"] > 0 and len(r["days"]) == 4
    r = client.post("/api/plan", json={"city": "深圳", "days": 2}).json()
    assert r["cities"] == ["深圳"]
    r = client.get("/api/pois", params={"city": "hongkong", "limit": 5}).json()
    assert r["city"] == "hongkong" and all(p["city"] == "香港" for p in r["pois"])
    r = client.get("/api/weather", params={"city": "澳门"}).json()
    assert r["weather"]["city"] == "澳门"
    r = client.get("/api/foods", params={"city": "foshan"}).json()
    assert r["foods"] and all(f["city"] == "佛山" for f in r["foods"])


def test_mcp_list_cities_and_multi_city_plan():
    r = handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                "params": {"name": "list_cities", "arguments": {}}})
    assert r["result"]["isError"] is False
    assert "hongkong" in r["result"]["content"][0]["text"]
    r = handle({"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                "params": {"name": "plan_trip", "arguments": {
                    "cities": ["guangzhou", "shenzhen", "zhuhai"], "days": 4}}})
    assert r["result"]["isError"] is False
    assert "intercity" in r["result"]["content"][0]["text"]


def test_tool_list_cities_counts():
    out = tool_list_cities()
    gz = next(c for c in out["cities"] if c["code"] == "guangzhou")
    assert gz["poi_count"] == 14 and gz["restaurant_count"] == 4  # 种子集
