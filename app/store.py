"""本地缓存库：SQLite 存储爬虫采集结果，带抓取时间戳与 TTL。

表：cache_items(city_code, kind, item_id, payload_json) 存 POI/餐厅；
cache_meta(city_code, kind, source, fetched_at, item_count) 存每城每类数据的来源与时间。
路径由 DATA_CACHE_PATH 配置，默认项目根 data_cache.sqlite3（已 gitignore）。
"""
from __future__ import annotations

import json
import os
import sqlite3
import time
from pathlib import Path

from .models import POI, Restaurant

DEFAULT_TTL_SEC = int(os.getenv("DATA_CACHE_TTL_SEC", str(24 * 3600)))


def cache_path() -> Path:
    return Path(os.getenv("DATA_CACHE_PATH", "data_cache.sqlite3"))


class CacheStore:
    def __init__(self, path: Path | str | None = None, ttl_sec: int = DEFAULT_TTL_SEC):
        self.path = Path(path) if path else cache_path()
        self.ttl_sec = ttl_sec
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS cache_items (
                city_code TEXT, kind TEXT, item_id TEXT, payload TEXT,
                PRIMARY KEY (city_code, kind, item_id));
            CREATE TABLE IF NOT EXISTS cache_meta (
                city_code TEXT, kind TEXT, source TEXT, fetched_at REAL,
                item_count INTEGER, PRIMARY KEY (city_code, kind));
            """)
        self._conn.commit()

    # ---------- 写入 ----------
    def put(self, city_code: str, kind: str, items: list, source: str,
            fetched_at: float | None = None) -> None:
        fetched_at = fetched_at if fetched_at is not None else time.time()
        with self._conn:
            self._conn.execute(
                "DELETE FROM cache_items WHERE city_code=? AND kind=?", (city_code, kind))
            self._conn.executemany(
                "INSERT OR REPLACE INTO cache_items VALUES (?,?,?,?)",
                [(city_code, kind, it.id, it.model_dump_json()) for it in items])
            self._conn.execute(
                "INSERT OR REPLACE INTO cache_meta VALUES (?,?,?,?,?)",
                (city_code, kind, source, fetched_at, len(items)))

    # ---------- 读取 ----------
    def meta(self, city_code: str, kind: str) -> dict | None:
        row = self._conn.execute(
            "SELECT source, fetched_at, item_count FROM cache_meta "
            "WHERE city_code=? AND kind=?", (city_code, kind)).fetchone()
        if not row:
            return None
        source, fetched_at, count = row
        return {"source": source, "fetched_at": fetched_at, "item_count": count,
                "fresh": (time.time() - fetched_at) < self.ttl_sec}

    def get(self, city_code: str, kind: str) -> tuple[list, dict | None]:
        meta = self.meta(city_code, kind)
        if not meta:
            return [], None
        model = POI if kind == "poi" else Restaurant
        rows = self._conn.execute(
            "SELECT payload FROM cache_items WHERE city_code=? AND kind=?",
            (city_code, kind)).fetchall()
        return [model.model_validate_json(r[0]) for r in rows], meta

    def status(self) -> list[dict]:
        rows = self._conn.execute(
            "SELECT city_code, kind, source, fetched_at, item_count FROM cache_meta "
            "ORDER BY city_code, kind").fetchall()
        return [{"city_code": r[0], "kind": r[1], "source": r[2],
                 "fetched_at": r[3], "item_count": r[4],
                 "fresh": (time.time() - r[3]) < self.ttl_sec} for r in rows]

    def close(self) -> None:
        self._conn.close()
