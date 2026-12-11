"""数据层：规划引擎与 API 的唯一数据入口，封装「实时 → 缓存 → 种子」降级链。

取数顺序（每城每类独立）：
1. 缓存新鲜（TTL 内）→ 直接读缓存，标注 source=cache（附原始来源与抓取时间）；
2. 缓存过期/miss → 实时抓取：有高德/百度 Key 时先走地图 API（仅景点），
   否则/失败走 OpenStreetMap Overpass；成功回填缓存，标注 source=live 通道名；
3. 实时失败 → 有过期缓存用过期缓存（标注 stale），没有则用内置种子数据（source=seed）。

环境变量：DATA_MODE=auto|live|seed（seed 强制离线种子，测试/演示用）、
DATA_CACHE_TTL_SEC、DATA_CACHE_PATH。
"""
from __future__ import annotations

import asyncio
import os
import time
from datetime import datetime, timezone

from .cities import CITIES
from .models import POI, Restaurant
from .seed_data import SEED_POIS, SEED_RESTAURANTS
from .store import CacheStore

_store: CacheStore | None = None


def get_store() -> CacheStore:
    global _store
    if _store is None:
        _store = CacheStore()
    return _store


def _seed(city_code: str, kind: str) -> list:
    pool = SEED_POIS if kind == "poi" else SEED_RESTAURANTS
    return [x for x in pool if x.city_code == city_code]


def _fetch_live(city_code: str, kind: str) -> tuple[list, str]:
    """实时抓取一条通道，返回 (items, 通道名)。失败抛异常。"""
    from .providers import select_provider
    provider, _ = select_provider()
    if kind == "poi" and provider.name in ("amap", "baidu"):
        items = asyncio.run(provider.search_pois("景点", 40, city_code))
        if len(items) >= 5:
            return items, provider.name
        raise RuntimeError(f"{provider.name} 返回景点不足（{len(items)}）")
    from .crawler import crawl_city_overpass, fetch_overpass, parse_overpass_pois, \
        parse_overpass_restaurants
    if kind == "poi":
        items = parse_overpass_pois(fetch_overpass(city_code, "poi"), city_code)
    else:
        items = parse_overpass_restaurants(fetch_overpass(city_code, "restaurant"), city_code)
    if len(items) < 3:
        raise RuntimeError(f"Overpass 返回数据不足（{len(items)}）")
    return items, "overpass"


def _fmt_time(ts: float | None) -> str:
    if not ts:
        return ""
    return datetime.fromtimestamp(ts, tz=timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M")


def get_city_data(city_code: str, kind: str = "poi", refresh: bool = False,
                  store: CacheStore | None = None, fetcher=None) -> dict:
    """取一城一类数据，返回 {items, source, state, fetched_at, note}。

    state 三态：live（本次实时抓取）/ cache（缓存，含 stale 过期缓存）/ seed（种子兜底）。
    fetcher 可注入以便测试（签名 fetcher(city_code, kind) -> (items, 通道名)）。
    """
    store = store or get_store()
    if os.getenv("DATA_MODE", "auto").lower() == "seed" and not refresh:
        return {"items": _seed(city_code, kind), "source": "seed", "state": "seed",
                "fetched_at": "", "note": "DATA_MODE=seed，强制种子数据"}
    cached, meta = store.get(city_code, kind)
    if cached and meta and meta["fresh"] and not refresh:
        return {"items": cached, "source": meta["source"], "state": "cache",
                "fetched_at": _fmt_time(meta["fetched_at"]),
                "note": f"缓存数据（源 {meta['source']}，{_fmt_time(meta['fetched_at'])} 抓取）"}
    try:
        items, channel = (fetcher or _fetch_live)(city_code, kind)
        store.put(city_code, kind, items, channel)
        return {"items": items, "source": channel, "state": "live",
                "fetched_at": _fmt_time(time.time()),
                "note": f"实时抓取（{channel}），已回填缓存"}
    except Exception as exc:
        if cached and meta:
            return {"items": cached, "source": meta["source"], "state": "cache",
                    "fetched_at": _fmt_time(meta["fetched_at"]),
                    "note": f"实时抓取失败（{exc}），使用过期缓存"}
        return {"items": _seed(city_code, kind), "source": "seed", "state": "seed",
                "fetched_at": "", "note": f"实时抓取失败（{exc}），降级种子数据"}


def get_pois(city_codes: list[str], refresh: bool = False,
             store: CacheStore | None = None, fetcher=None) -> tuple[list[POI], dict]:
    """多城景点池 + 每城数据来源标注。"""
    pool: list[POI] = []
    sources: dict[str, dict] = {}
    for code in city_codes:
        result = get_city_data(code, "poi", refresh, store, fetcher)
        items = list(result["items"])
        if result["state"] != "seed":
            # 实时池合并种子代表景点（去重），保证经典地标不被长尾 POI 淹没
            names = {p.name for p in items}
            items += [p for p in _seed(code, "poi") if p.name not in names]
        pool += items
        sources[code] = {k: result[k] for k in ("source", "state", "fetched_at", "note")}
    return pool, sources


def get_restaurants(city_codes: list[str], refresh: bool = False,
                    store: CacheStore | None = None, fetcher=None) -> list[Restaurant]:
    pool: list[Restaurant] = []
    for code in city_codes:
        pool += get_city_data(code, "restaurant", refresh, store, fetcher)["items"]
    return pool


def refresh_city(city_code: str, store: CacheStore | None = None, fetcher=None) -> dict:
    """手动刷新某城景点+餐厅（绕过 TTL 强制实时抓取，失败降级并如实标注）。"""
    out = {}
    for kind in ("poi", "restaurant"):
        result = get_city_data(city_code, kind, refresh=True, store=store, fetcher=fetcher)
        out[kind] = {"count": len(result["items"]), "source": result["source"],
                     "state": result["state"], "fetched_at": result["fetched_at"],
                     "note": result["note"]}
    return {"city_code": city_code, **out}


def data_status(store: CacheStore | None = None) -> dict:
    """各城数据状态：来源、条数、更新时间、新鲜度；无缓存的城市标注 seed。"""
    store = store or get_store()
    rows = {(r["city_code"], r["kind"]): r for r in store.status()}
    cities = []
    for city in CITIES:
        entry = {"city_code": city.code, "city": city.name}
        for kind in ("poi", "restaurant"):
            row = rows.get((city.code, kind))
            if row:
                entry[kind] = {"source": row["source"], "state": "cache",
                               "count": row["item_count"], "fresh": row["fresh"],
                               "fetched_at": _fmt_time(row["fetched_at"])}
            else:
                entry[kind] = {"source": "seed", "state": "seed",
                               "count": len(_seed(city.code, kind)),
                               "fresh": False, "fetched_at": ""}
        cities.append(entry)
    return {"ttl_sec": store.ttl_sec, "cities": cities}
