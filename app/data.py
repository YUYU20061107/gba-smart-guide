"""景点数据入口（种子兜底集）。

正式数据经数据层实时采集：app/datalayer.py（高德/百度 API 或 OSM Overpass
→ SQLite 缓存 → 种子兜底）。本模块的 POIS 仅为种子集，供离线演示与测试；
规划引擎消费数据层返回的景点池，不写死本数据集。
"""
from __future__ import annotations

from .models import POI
from .seed_data import SEED_POIS

POIS: list[POI] = list(SEED_POIS)
GUANGZHOU_POIS = [p for p in POIS if p.city_code == "guangzhou"]
POI_MAP = {p.id: p for p in POIS}
ALL_INTERESTS = sorted({c for p in POIS for c in p.categories} |
                       {"海滩", "海岛", "温泉", "世界遗产", "乐园", "博物馆"})

# 常用出发点（酒店/枢纽近似坐标）
START_POINTS: dict[str, tuple[float, float]] = {
    "花城广场": (23.1187, 113.3216),
    "广州南站": (22.9886, 113.2693),
    "广州站": (23.1507, 113.2559),
    "广州东站": (23.1524, 113.3243),
    "北京路": (23.1248, 113.2644),
    "白云机场": (23.3924, 113.2988),
}


def pois_of_city(city_code: str) -> list[POI]:
    return [p for p in POIS if p.city_code == city_code]
