"""拥挤度模型：景点热度 × 时段 × 周末/节假日加权 → 低/中/高/极高。"""
from __future__ import annotations
from datetime import date
from .models import POI

# 简化节假日（月-日区间演示）
HOLIDAYS = {(1,1),(5,1),(5,2),(5,3),(10,1),(10,2),(10,3),(10,4),(10,5),(10,6),(10,7)}

def crowd_score(poi: POI, hour: int, on: date | None = None) -> float:
    on = on or date.today()
    base = (poi.rating - 4.0) * 40          # 热门景点基线
    if 10 <= hour <= 12 or 14 <= hour <= 16:
        base += 25                           # 上午/下午高峰
    if hour >= 19 and "夜景" in poi.categories:
        base += 20
    if on.weekday() >= 5:
        base += 18                           # 周末加权
    if (on.month, on.day) in HOLIDAYS:
        base += 30                           # 节假日加权
    return max(0.0, min(100.0, base))

def crowd_level(poi: POI, hour: int, on: date | None = None) -> str:
    s = crowd_score(poi, hour, on)
    return "低" if s < 35 else "中" if s < 55 else "高" if s < 75 else "极高"

def crowd_tip(level: str) -> str:
    return {"低": "人少体验佳", "中": "正常客流", "高": "建议错峰或提前预约",
            "极高": "人流极大，强烈建议改时段"}.get(level, "")
