"""爬虫/缓存/降级链测试：录制样本解析、TTL、实时→缓存→种子，不依赖真实网络。"""
import json
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.crawler import (build_overpass_query, parse_overpass_pois,
                         parse_overpass_restaurants)
from app.datalayer import data_status, get_city_data, get_pois, refresh_city
from app.main import app
from app.models import POI
from app.store import CacheStore

FIXTURES = Path(__file__).parent / "fixtures"


def _sample(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def _fake_poi(city_code="shenzhen"):
    return POI(id="fake-1", name="假景点", lat=22.54, lng=114.05,
               city="深圳", city_code=city_code, source="overpass")


# ---------- 爬虫解析 ----------
def test_overpass_query_builder():
    q = build_overpass_query("shenzhen", "poi")
    assert "tourism" in q and 'area["name"="深圳市"]' in q
    q = build_overpass_query("macau", "restaurant")
    assert "amenity" in q and "restaurant" in q


def test_parse_overpass_pois_sample():
    pois = parse_overpass_pois(_sample("overpass_sample.json"), "shenzhen")
    # 无名元素跳过、同名去重：5 条样本 → 3 个 POI
    assert [p.name for p in pois] == ["世界之窗", "莲花山公园", "深圳博物馆"]
    assert pois[0].source == "overpass" and pois[0].city_code == "shenzhen"
    assert pois[1].categories == ["自然"]          # leisure=park
    assert pois[2].indoor is True                  # tourism=museum
    # 内地坐标已转 GCJ-02（与 WGS-84 原值有偏移）
    assert abs(pois[0].lat - 22.5343) > 1e-4


def test_parse_overpass_restaurants_sample():
    rests = parse_overpass_restaurants(
        _sample("overpass_restaurants_sample.json"), "shenzhen")
    assert len(rests) == 2 and rests[0].name == "润园四季椰子鸡"
    assert rests[1].cuisine == "dim_sum/cantonese"


def test_parse_hk_no_gcj_offset():
    payload = {"elements": [{"type": "node", "id": 1, "lat": 22.2748, "lon": 114.1448,
                             "tags": {"tourism": "attraction", "name": "太平山顶"}}]}
    poi = parse_overpass_pois(payload, "hongkong")[0]
    assert (poi.lat, poi.lng) == (22.2748, 114.1448)   # 港澳保持 WGS-84
    assert poi.ticket_currency == "HKD"


# ---------- 缓存 TTL ----------
def test_cache_ttl_fresh_and_stale(tmp_path):
    store = CacheStore(tmp_path / "c.sqlite3", ttl_sec=3600)
    store.put("shenzhen", "poi", [_fake_poi()], "overpass")
    items, meta = store.get("shenzhen", "poi")
    assert len(items) == 1 and meta["fresh"] and meta["source"] == "overpass"
    # 回拨抓取时间到 2 小时前 → 过期
    store.put("shenzhen", "poi", [_fake_poi()], "overpass",
              fetched_at=time.time() - 7200)
    _, meta = store.get("shenzhen", "poi")
    assert meta["fresh"] is False


# ---------- 降级链 ----------
def test_chain_live_then_cache(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_MODE", "auto")
    store = CacheStore(tmp_path / "c.sqlite3", ttl_sec=3600)
    calls = []

    def fetcher(code, kind):
        calls.append((code, kind))
        return [_fake_poi(code)], "overpass"

    r1 = get_city_data("shenzhen", "poi", store=store, fetcher=fetcher)
    assert r1["state"] == "live" and r1["source"] == "overpass"
    r2 = get_city_data("shenzhen", "poi", store=store, fetcher=fetcher)
    assert r2["state"] == "cache" and len(calls) == 1   # 第二次命中缓存不抓取
    r3 = get_city_data("shenzhen", "poi", refresh=True, store=store, fetcher=fetcher)
    assert r3["state"] == "live" and len(calls) == 2    # 手动刷新绕过 TTL


def test_chain_live_fail_stale_cache_then_seed(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_MODE", "auto")
    store = CacheStore(tmp_path / "c.sqlite3", ttl_sec=0)  # TTL=0 恒过期

    def boom(code, kind):
        raise RuntimeError("network down")

    # 无缓存 + 实时失败 → 种子
    r = get_city_data("zhuhai", "poi", store=store, fetcher=boom)
    assert r["state"] == "seed" and len(r["items"]) >= 8
    # 有过期缓存 + 实时失败 → 过期缓存
    store.put("zhuhai", "poi", [_fake_poi("zhuhai")], "overpass",
              fetched_at=time.time() - 99999)
    r = get_city_data("zhuhai", "poi", store=store, fetcher=boom)
    assert r["state"] == "cache" and "过期缓存" in r["note"]


def test_seed_mode_forced(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_MODE", "seed")
    store = CacheStore(tmp_path / "c.sqlite3")

    def fetcher(code, kind):  # 不应被调用
        raise AssertionError("seed 模式不应实时抓取")

    r = get_city_data("guangzhou", "poi", store=store, fetcher=fetcher)
    assert r["state"] == "seed" and len(r["items"]) == 14


def test_refresh_and_status(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_MODE", "auto")
    store = CacheStore(tmp_path / "c.sqlite3")
    out = refresh_city("shenzhen", store=store,
                       fetcher=lambda c, k: ([_fake_poi(c)], "overpass"))
    assert out["poi"]["state"] == "live" and out["poi"]["count"] == 1
    status = data_status(store=store)
    sz = next(c for c in status["cities"] if c["city_code"] == "shenzhen")
    assert sz["poi"]["source"] == "overpass" and sz["poi"]["fresh"] is True
    gz = next(c for c in status["cities"] if c["city_code"] == "guangzhou")
    assert gz["poi"]["state"] == "seed"      # 未抓取城市标注种子


def test_get_pois_multi_city_sources(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_MODE", "seed")
    pool, sources = get_pois(["guangzhou", "shenzhen", "zhuhai"],
                             store=CacheStore(tmp_path / "c.sqlite3"))
    assert {p.city_code for p in pool} == {"guangzhou", "shenzhen", "zhuhai"}
    assert all(s["state"] == "seed" for s in sources.values())


# ---------- API 端点 ----------
def test_api_refresh_and_data_status(monkeypatch, tmp_path):
    monkeypatch.setenv("DATA_MODE", "seed")
    monkeypatch.setenv("DATA_CACHE_PATH", str(tmp_path / "api.sqlite3"))
    import app.datalayer as dl
    dl._store = None
    client = TestClient(app)
    r = client.get("/api/data-status").json()
    assert len(r["cities"]) == 11
    r = client.post("/api/plan", json={
        "cities": ["广州", "深圳", "珠海"], "days": 4, "budget": 3000}).json()
    assert r["cities"] == ["广州", "深圳", "珠海"]
    assert set(r["data_sources"]) == {"guangzhou", "shenzhen", "zhuhai"}
    assert all(s["state"] == "seed" for s in r["data_sources"].values())
    dl._store = None
