"""行程规划引擎：筛选打分 → 地理聚类分日 → 最近邻+2-opt 排序 → 时间轴排程 → 预算估算。

v2.0 大湾区多城：天数按城市分配，跨城日自动插入城际交通段并预留时间/预算，
港澳门票与餐饮按本币标价、预算折算人民币。
纯函数、无外部依赖，演示模式与真实模式共用同一引擎。
"""
from __future__ import annotations

import math
from datetime import date

from .cities import CITY_MAP, CURRENCY_SYMBOL, TO_CNY, resolve_cities
from .data import START_POINTS
from .intercity import intercity_leg, leg_total_minutes
from .models import (
    BudgetBreakdown, DayPlan, IntercityLeg, POI, Preferences, Restaurant, Rhythm,
    TimelineItem, Transport, WeatherInfo,
)

EARTH_R_KM = 6371.0
CAPACITY = {Rhythm.relaxed: 3, Rhythm.normal: 4, Rhythm.intense: 5}
# 交通方式：平均速度 km/h、固定等待分钟、每公里成本（元）
TRANSPORT_PROFILE = {
    Transport.walk: (4.5, 0, 0.0),
    Transport.transit: (22.0, 8, 0.35),
    Transport.driving: (30.0, 3, 2.2),
}
DAY_COLORS = ["#002FA7", "#E4572E", "#1B998B", "#7B2D8B", "#C49002", "#2E6F4E", "#B23A48"]


def haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lng1, lat2, lng2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    d = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2)
    return 2 * EARTH_R_KM * math.asin(math.sqrt(d))


def travel_minutes(dist_km: float, transport: Transport) -> int:
    speed, wait, _ = TRANSPORT_PROFILE[transport]
    # 城市路网绕行系数 1.3
    return max(5, round(dist_km * 1.3 / speed * 60) + wait)


def leg_cost(dist_km: float, transport: Transport) -> float:
    _, _, per_km = TRANSPORT_PROFILE[transport]
    if transport is Transport.transit:
        return max(2.0, round(dist_km * per_km))  # 地铁起步价
    return round(dist_km * per_km, 1)


# ---------------------------------------------------------------- 筛选打分
def score_poi(poi: POI, prefs: Preferences, weather: WeatherInfo | None = None,
              theme_ids: set[str] | None = None) -> float:
    score = poi.rating * 2.0
    if theme_ids and poi.id in theme_ids:
        score += 12.0                      # 主题路线优先
    if weather is not None:
        if any(w in weather.condition for w in ("雨", "雷")):
            score += 6.0 if poi.indoor else -6.0   # 雨天优先室内
        if weather.temp_high >= 35 and not poi.indoor and poi.duration_min >= 180:
            score -= 4.0                   # 酷暑避开长时户外
    hits = len(set(poi.categories) & set(prefs.interests))
    score += hits * 3.0
    if prefs.companions in ("亲子", "带娃", "孩子") and "亲子" in poi.categories:
        score += 2.0
    if prefs.companions in ("老人", "父母") and poi.duration_min > 240:
        score -= 2.0
    if prefs.budget is not None and prefs.budget < 800 and ticket_cny(poi) > 100:
        score -= 3.0
    return score


def select_pois(pois: list[POI], prefs: Preferences,
                weather: WeatherInfo | None = None,
                theme_ids: set[str] | None = None) -> list[POI]:
    """按得分贪心选取，兼顾预算：门票总和不超过预算的 45%（留给交通餐饮）。"""
    want = CAPACITY[prefs.rhythm] * prefs.days
    ranked = sorted(pois, key=lambda p: score_poi(p, prefs, weather, theme_ids), reverse=True)
    ticket_cap = prefs.budget * 0.45 if prefs.budget else float("inf")
    chosen, spent = [], 0.0
    for poi in ranked:
        if len(chosen) >= want:
            break
        if spent + ticket_cny(poi) > ticket_cap and len(chosen) >= prefs.days:
            continue
        chosen.append(poi)
        spent += ticket_cny(poi)
    # 预算卡得太死导致数量不足时，放宽补齐（宁可超一点也不给空行程）
    if len(chosen) < min(want, len(ranked)):
        for poi in ranked:
            if poi not in chosen:
                chosen.append(poi)
            if len(chosen) >= want:
                break
    return chosen


# ---------------------------------------------------------------- 地理聚类
def cluster_by_day(pois: list[POI], days: int) -> list[list[POI]]:
    """确定性 k-means（最远点初始化），再做容量平衡：超员簇把离质心最远者挪到最空簇。"""
    if days <= 1 or len(pois) <= days:
        return [pois] if days == 1 else [[p] for p in pois] + [[]] * (days - len(pois))
    centers = [pois[0]]
    while len(centers) < days:
        nxt = max(pois, key=lambda p: min(
            haversine_km((p.lat, p.lng), (c.lat, c.lng)) for c in centers))
        centers.append(nxt)
    cents = [(c.lat, c.lng) for c in centers]
    groups: list[list[POI]] = [[] for _ in range(days)]
    for _ in range(20):
        groups = [[] for _ in range(days)]
        for p in pois:
            i = min(range(days), key=lambda k: haversine_km((p.lat, p.lng), cents[k]))
            groups[i].append(p)
        new = []
        for g, old in zip(groups, cents):
            new.append((sum(p.lat for p in g) / len(g), sum(p.lng for p in g) / len(g)) if g else old)
        if new == cents:
            break
        cents = new
    cap = math.ceil(len(pois) / days)
    for _ in range(50):
        over = [g for g in groups if len(g) > cap]
        under = [g for g in groups if len(g) < cap]
        if not over or not under:
            break
        src, dst = over[0], under[0]
        dc = (sum(p.lat for p in dst) / len(dst), sum(p.lng for p in dst) / len(dst)) if dst else cents[groups.index(dst)]
        move = min(src, key=lambda p: haversine_km((p.lat, p.lng), dc))
        src.remove(move)
        dst.append(move)
    return [g for g in groups if g] or [pois]


# ---------------------------------------------------------------- 路线排序
def route_length(order: list[POI], start: tuple[float, float]) -> float:
    pts = [start] + [(p.lat, p.lng) for p in order]
    return sum(haversine_km(pts[i], pts[i + 1]) for i in range(len(pts) - 1))


def nearest_neighbor(pois: list[POI], start: tuple[float, float]) -> list[POI]:
    rest, order, cur = list(pois), [], start
    while rest:
        nxt = min(rest, key=lambda p: haversine_km(cur, (p.lat, p.lng)))
        order.append(nxt)
        rest.remove(nxt)
        cur = (nxt.lat, nxt.lng)
    return order


def two_opt(order: list[POI], start: tuple[float, float]) -> list[POI]:
    """2-opt 局部优化（开放路径，起点固定为出发地）。"""
    best = list(order)
    improved = True
    while improved:
        improved = False
        for i in range(len(best) - 1):
            for j in range(i + 1, len(best)):
                cand = best[:i] + best[i:j + 1][::-1] + best[j + 1:]
                if route_length(cand, start) < route_length(best, start) - 1e-9:
                    best, improved = cand, True
    return best


def order_day(pois: list[POI], start: tuple[float, float]) -> list[POI]:
    return two_opt(nearest_neighbor(pois, start), start)


# ---------------------------------------------------------------- 时间轴
def _fmt(minutes: int) -> str:
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def ticket_cny(poi: POI) -> float:
    """门票折算人民币（港澳本币标价）。"""
    return round(poi.ticket * TO_CNY.get(poi.ticket_currency, 1.0), 1)


def build_timeline(order: list[POI], start: tuple[float, float],
                   prefs: Preferences, start_time: str = "09:00",
                   travel_date=None,
                   intercity: IntercityLeg | None = None,
                   city_code: str = "guangzhou",
                   restaurants: list[Restaurant] | None = None) -> tuple[list[TimelineItem], float, float]:
    """返回 (时间轴, 当日里程km, 当日成本合计-人民币)。午餐/晚餐自动插入。

    intercity 非空时（跨城日）在时间轴开头插入城际段，景点排程顺延。
    """
    h, m = map(int, start_time.split(":"))
    clock = h * 60 + m
    items: list[TimelineItem] = []
    cur, dist_total, cost_total = start, 0.0, 0.0
    lunch_done = dinner_done = False
    meal_cost = 45.0 if (prefs.budget or 1500) < 1000 else 80.0
    if intercity is not None and intercity.duration_min > 0:
        total_min = leg_total_minutes(intercity, city_code)
        items.append(TimelineItem(
            kind="intercity",
            title=f"城际交通 · {intercity.from_city}→{intercity.to_city}（{intercity.mode}）",
            start=_fmt(clock), end=_fmt(clock + total_min),
            detail=(f"{intercity.from_station} → {intercity.to_station}，"
                    f"车程约{intercity.duration_min}分钟（含进出站/过关缓冲共{total_min}分钟）"
                    + (f"；{intercity.note}" if intercity.note else "")),
            cost=intercity.cost))
        clock += total_min
        cost_total += intercity.cost

    def maybe_meal(clock: int, lunch_done: bool, dinner_done: bool, at=start):
        # 美食层：按当前位置+所在城市就近插入真实餐厅（含人均与招牌菜）
        from .food import nearest_restaurant
        if not lunch_done and clock >= 12 * 60:
            r = nearest_restaurant(at[0], at[1], max_price=meal_cost * 1.6, city_code=city_code, pool=restaurants)
            sym = CURRENCY_SYMBOL.get(r.currency, "¥")
            items.append(TimelineItem(kind="meal", title=f"午餐 · {r.name}", start=_fmt(clock),
                                      end=_fmt(clock + 60),
                                      detail=f"{r.cuisine}，招牌：{r.signature}，人均约{sym}{r.avg_price:.0f}",
                                      cost=round(r.avg_price * TO_CNY.get(r.currency, 1.0), 1)))
            return clock + 60, True, dinner_done
        if not dinner_done and clock >= 18 * 60 + 30:
            r = nearest_restaurant(at[0], at[1], max_price=meal_cost * 1.8, city_code=city_code, pool=restaurants)
            sym = CURRENCY_SYMBOL.get(r.currency, "¥")
            items.append(TimelineItem(kind="meal", title=f"晚餐 · {r.name}", start=_fmt(clock),
                                      end=_fmt(clock + 60),
                                      detail=f"{r.cuisine}，招牌：{r.signature}，人均约{sym}{r.avg_price:.0f}",
                                      cost=round(r.avg_price * TO_CNY.get(r.currency, 1.0), 1)))
            return clock + 60, lunch_done, True
        return clock, lunch_done, dinner_done

    for poi in order:
        d = haversine_km(cur, (poi.lat, poi.lng))
        t = travel_minutes(d, prefs.transport)
        c = leg_cost(d, prefs.transport)
        items.append(TimelineItem(
            kind="transport", title=f"前往{poi.name}", start=_fmt(clock), end=_fmt(clock + t),
            detail=f"{d:.1f} km · 约{t}分钟", cost=c))
        clock += t
        dist_total += d
        cost_total += c
        clock, lunch_done, dinner_done = maybe_meal(clock, lunch_done, dinner_done, at=cur)
        from .crowd import crowd_level, crowd_tip
        level = crowd_level(poi, clock // 60, travel_date)
        ticket_note = (f"，门票{CURRENCY_SYMBOL.get(poi.ticket_currency, '¥')}{poi.ticket:.0f}"
                       if poi.ticket_currency != "CNY" and poi.ticket else "")
        items.append(TimelineItem(
            kind="poi", crowd=level,
            warning=crowd_tip(level) if level in ("高", "极高") else "", title=poi.name, start=_fmt(clock), end=_fmt(clock + poi.duration_min),
            detail=f"{poi.description}（{poi.open_hours}{ticket_note}）", poi_id=poi.id,
            cost=ticket_cny(poi)))
        clock += poi.duration_min
        cost_total += ticket_cny(poi)
        cur = (poi.lat, poi.lng)
    if not lunch_done and clock > 11 * 60:
        clock, lunch_done, dinner_done = maybe_meal(max(clock, 12 * 60), lunch_done, dinner_done, at=cur)
    return items, round(dist_total, 2), round(cost_total, 1)


def day_theme(pois: list[POI]) -> str:
    from collections import Counter
    cats = Counter(c for p in pois for c in p.categories)
    districts = Counter(p.district for p in pois if p.district)
    top = cats.most_common(1)[0][0] if cats else "城市漫游"
    city = pois[0].city if pois else "广州"
    area = districts.most_common(1)[0][0] if districts else city
    return f"{city} · {area} · {top}之旅" if area != city else f"{city} · {top}之旅"


def allocate_days(cities: list[str], days: int, pool: list[POI]) -> list[tuple[str, int]]:
    """把总天数分配到各城市：每城至少 1 天，多余天数按景点池规模轮转加给靠前城市。

    天数少于城市数时只取前 days 个城市（调用方负责在 notes 里说明）。
    """
    cities = cities[:days] if days < len(cities) else list(cities)
    alloc = {c: 1 for c in cities}
    extra = days - len(cities)
    # 权重：该城在池中的景点数（广州池最大，通常多分一天）
    weight = {c: sum(1 for p in pool if p.city_code == c) for c in cities}
    order = sorted(cities, key=lambda c: -weight[c])
    i = 0
    while extra > 0:
        alloc[order[i % len(order)]] += 1
        extra -= 1
        i += 1
    return [(c, alloc[c]) for c in cities]


# ---------------------------------------------------------------- 主入口
def plan_trip(pois: list[POI], prefs: Preferences, start_time: str = "09:00",
              weather: WeatherInfo | None = None, theme_ids: set[str] | None = None,
              travel_date=None,
              restaurants: list[Restaurant] | None = None) -> tuple[list[DayPlan], BudgetBreakdown]:
    """多城联游规划：按 prefs.cities 顺序分配天数，逐城筛选聚类，跨城日插城际段。

    单城（默认广州）行为与 v1 一致。景点池先按城市过滤；某城池为空时跳过该城。
    """
    cities = resolve_cities(prefs.cities)
    pool_by_city = {c: [p for p in pois if p.city_code == c] for c in cities}
    cities = [c for c in cities if pool_by_city[c]] or cities[:1]
    allocation = allocate_days(cities, prefs.days, pois)

    day_plans: list[DayPlan] = []
    tickets = transport_cost = intercity_cost = meals = 0.0
    day_no = 0
    prev_code: str | None = None
    for code, city_days in allocation:
        city = CITY_MAP[code]
        # 出发点：广州用偏好出发点，其余城市用市中心
        if code == "guangzhou":
            start = START_POINTS.get(prefs.start_point, START_POINTS["花城广场"])
        else:
            start = (city.lat, city.lng)
        leg = intercity_leg(prev_code, code) if prev_code else None
        # 跨城日容量扣减：长途城际（总占用>2.5h）当天少排 1 个景点
        sub = prefs.model_copy(update={"days": city_days})
        chosen = select_pois(pool_by_city[code], sub, weather, theme_ids)
        if leg and leg_total_minutes(leg, code) > 150 and len(chosen) > city_days * 2:
            chosen = chosen[:-1]
        groups = cluster_by_day(chosen, city_days)
        for j, group in enumerate(groups):
            day_no += 1
            order = order_day(group, start)
            day_leg = leg if j == 0 else None
            timeline, dist, _ = build_timeline(
                order, start, prefs, start_time, travel_date,
                intercity=day_leg, city_code=code, restaurants=restaurants)
            day_cost = sum(it.cost for it in timeline)
            tickets += sum(ticket_cny(p) for p in order)
            transport_cost += sum(it.cost for it in timeline if it.kind == "transport")
            intercity_cost += sum(it.cost for it in timeline if it.kind == "intercity")
            meals += sum(it.cost for it in timeline if it.kind == "meal")
            day_plans.append(DayPlan(
                day=day_no, city=city.name, city_code=code, intercity=day_leg,
                theme=day_theme(order), pois=order, timeline=timeline,
                polyline=[[start[0], start[1]]] + [[p.lat, p.lng] for p in order],
                distance_km=dist, cost=round(day_cost, 1)))
        prev_code = code
    total = round(tickets + transport_cost + intercity_cost + meals, 1)
    budget = BudgetBreakdown(
        tickets=round(tickets, 1), transport=round(transport_cost, 1),
        intercity=round(intercity_cost, 1),
        meals=round(meals, 1), total=total, budget=prefs.budget,
        within_budget=(total <= prefs.budget) if prefs.budget else None)
    return day_plans, budget


def demo_weather(on: date | None = None, city_code: str = "guangzhou") -> WeatherInfo:
    """演示天气：按日期+城市确定性生成，避免每次刷新乱跳。"""
    on = on or date.today()
    seed = on.toordinal() + sum(ord(c) for c in city_code)
    conditions = [("晴", "紫外线较强，备好防晒与水"), ("多云", "体感舒适，适合户外漫步"),
                  ("多云转晴", "早晚微凉，带一件薄外套"), ("阵雨", "备伞，优先室内景点"),
                  ("晴间多云", "适合登塔看日落")]
    cond, tip = conditions[seed % len(conditions)]
    low = 18 + seed % 8
    city_name = CITY_MAP[city_code].name if city_code in CITY_MAP else "广州"
    return WeatherInfo(city=city_name, condition=cond, temp_low=low,
                       temp_high=low + 6 + seed % 4,
                       wind="东南风 2-3 级", tip=tip, source="demo")
