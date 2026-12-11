"""美食层（种子兜底集）：正式餐厅数据经数据层实时采集，见 app/datalayer.py。"""
from __future__ import annotations

from .models import Restaurant
from .planner import haversine_km
from .seed_data import SEED_RESTAURANTS

RESTAURANTS: list[Restaurant] = list(SEED_RESTAURANTS)
GUANGZHOU_RESTAURANTS = [r for r in RESTAURANTS if r.city_code == "guangzhou"]


def nearest_restaurant(lat: float, lng: float,
                       max_price: float | None = None,
                       city_code: str | None = None,
                       pool: list[Restaurant] | None = None) -> Restaurant:
    pool = list(pool) if pool else list(RESTAURANTS)
    if city_code:
        in_city = [r for r in pool if r.city_code == city_code]
        if in_city:
            pool = in_city
    pool = [r for r in pool if max_price is None or r.avg_price <= max_price] or pool
    return min(pool, key=lambda r: haversine_km((lat, lng), (r.lat, r.lng)))


def restaurants_of_city(city_code: str) -> list[Restaurant]:
    return [r for r in RESTAURANTS if r.city_code == city_code]
