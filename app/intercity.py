"""城际交通库：大湾区主要城对的枢纽、方式、时长与参考票价（人民币/人）。

显式收录高频城对（高铁/城际/地铁/大巴/轮渡/港珠澳大桥穿梭巴士），
未收录城对按城市中心距估算大巴/高铁并标注估算。时长为车程，不含进出站缓冲。
"""
from __future__ import annotations

import math

from .cities import CITY_MAP
from .models import IntercityLeg

# (from,to) 无序对 -> (方式, from枢纽, to枢纽, 分钟, 票价元, 备注)；方向自动对调枢纽
_ROUTES: dict[tuple[str, str], tuple[str, str, str, int, float, str]] = {
    ("guangzhou", "shenzhen"): ("高铁", "广州南站", "深圳北站", 36, 74.5, "广深港高铁，班次密集；广州东至深圳站城际约 75 分钟"),
    ("guangzhou", "zhuhai"): ("城际铁路", "广州南站", "珠海站（拱北）", 60, 70, "广珠城际，珠海站出站即拱北口岸"),
    ("guangzhou", "foshan"): ("地铁", "广州西塱/沙园", "佛山祖庙", 40, 7, "广佛线直达，也可广州南至佛山西高铁约 15 分钟"),
    ("guangzhou", "dongguan"): ("高铁", "广州南站", "虎门站", 17, 34.5, "广深港高铁；或穗莞深城际"),
    ("guangzhou", "huizhou"): ("高铁", "广州南站", "惠州南站", 65, 99, "厦深铁路；巽寮湾/双月湾需再转大巴约 1 小时"),
    ("guangzhou", "zhongshan"): ("城际铁路", "广州南站", "中山站", 35, 40, "广珠城际"),
    ("guangzhou", "jiangmen"): ("城际铁路", "广州南站", "江门站", 45, 45, "广珠城际江门支线；开平碉楼再转公交约 1 小时"),
    ("guangzhou", "zhaoqing"): ("高铁", "广州南站", "肇庆东站", 40, 58, "南广高铁；或广佛肇城际至鼎湖山站"),
    ("guangzhou", "hongkong"): ("高铁", "广州南站", "香港西九龙站", 48, 215, "广深港高铁，西九龙站内地口岸区一地两检"),
    ("guangzhou", "macau"): ("城际铁路+步行过关", "广州南站", "珠海站（拱北）", 60, 70, "广珠城际至珠海站，步行经拱北口岸入澳"),
    ("shenzhen", "zhuhai"): ("大巴（深中通道）", "深圳机场/福田汽车站", "珠海拱北", 90, 100, "经深中通道跨海大巴；或蛇口至九洲港轮渡约 70 分钟"),
    ("shenzhen", "hongkong"): ("高铁/地铁过关", "深圳北站/福田站", "香港西九龙站", 18, 75, "高铁 14-18 分钟；或福田/罗湖口岸地铁过关"),
    ("shenzhen", "dongguan"): ("高铁", "深圳北站", "虎门站", 25, 40, "广深港高铁；或穗莞深城际"),
    ("shenzhen", "huizhou"): ("高铁", "深圳北站", "惠州南站", 35, 40, "厦深铁路；巽寮湾再转大巴"),
    ("shenzhen", "foshan"): ("高铁", "深圳北站", "广州南站换乘佛山西", 60, 90, "经广州南同站换乘"),
    ("shenzhen", "macau"): ("轮渡", "深圳蛇口邮轮母港", "澳门外港码头", 60, 210, "喷射飞航约 1 小时；或大巴经深中通道至珠海拱北过关"),
    ("zhuhai", "macau"): ("步行过关", "拱北口岸", "澳门关闸", 20, 0, "珠海站旁拱北口岸步行过关，入澳后乘发财车/巴士"),
    ("zhuhai", "hongkong"): ("港珠澳大桥穿梭巴士", "港珠澳大桥珠海口岸", "港珠澳大桥香港口岸", 45, 58, "金巴约 40-45 分钟，24 小时运营"),
    ("hongkong", "macau"): ("港珠澳大桥穿梭巴士", "港珠澳大桥香港口岸", "港珠澳大桥澳门口岸", 45, 65, "金巴约 40-45 分钟；或港澳码头喷射飞航约 60 分钟"),
    ("foshan", "zhaoqing"): ("城际铁路", "佛山西站", "鼎湖山站", 45, 35, "广佛肇城际"),
    ("foshan", "jiangmen"): ("大巴", "佛山汽车站", "江门汽车总站", 80, 55, "广佛江高速大巴"),
    ("foshan", "zhongshan"): ("大巴", "佛山汽车站", "中山汽车总站", 90, 60, "或经广州南换乘城际"),
    ("zhuhai", "zhongshan"): ("城际铁路", "珠海站", "中山站", 30, 35, "广珠城际"),
    ("zhongshan", "jiangmen"): ("城际铁路", "中山站", "江门站", 30, 35, "广珠城际江门支线（经小榄）"),
    ("zhuhai", "jiangmen"): ("大巴", "珠海拱北汽车站", "江门汽车总站", 90, 60, "西部沿海高速大巴；或经中山换乘城际"),
    ("dongguan", "huizhou"): ("城际铁路", "东莞西站", "惠州北站", 60, 55, "莞惠城际"),
    ("dongguan", "foshan"): ("城际铁路", "东莞西站", "佛山西站", 70, 65, "广佛环线/佛莞城际"),
    ("jiangmen", "zhaoqing"): ("大巴", "江门汽车总站", "肇庆汽车总站", 110, 70, "江肇高速大巴"),
    ("huizhou", "hongkong"): ("高铁", "惠州南站", "香港西九龙站", 65, 120, "厦深铁路转广深港高铁（深圳北换乘）"),
    ("dongguan", "hongkong"): ("高铁", "虎门站", "香港西九龙站", 35, 178, "广深港高铁直达"),
    ("zhongshan", "shenzhen"): ("大巴（深中通道）", "中山汽车总站", "深圳福田汽车站", 70, 80, "深中通道通车后约 1 小时出头"),
    ("zhongshan", "hongkong"): ("轮渡", "中山港", "香港中港城码头", 75, 190, "中山港客运联营轮渡约 75 分钟"),
    ("jiangmen", "macau"): ("大巴+步行过关", "江门汽车总站", "珠海拱北口岸", 100, 65, "大巴至拱北后步行过关入澳"),
    ("zhaoqing", "hongkong"): ("高铁", "肇庆东站", "香港西九龙站", 95, 260, "南广高铁转广深港高铁（广州南换乘）"),
}

# 进出站/过关缓冲（分钟）：跨城日时间轴在车程外预留
BUFFER_MIN = 40
BORDER_BUFFER_MIN = 60  # 涉及港澳时


def _haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lng1, lat2, lng2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    d = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2)
    return 2 * 6371.0 * math.asin(math.sqrt(d))


def intercity_leg(from_code: str, to_code: str) -> IntercityLeg:
    """查城际段；同城返回零时长段，未收录城对按距离估算并标注。"""
    a, b = CITY_MAP[from_code], CITY_MAP[to_code]
    if from_code == to_code:
        return IntercityLeg(from_city=a.name, to_city=b.name, mode="同城",
                            from_station=a.hub, to_station=b.hub,
                            duration_min=0, cost=0)
    direct = _ROUTES.get((from_code, to_code))
    if direct:
        mode, fs, ts, mins, cost, note = direct
        return IntercityLeg(from_city=a.name, to_city=b.name, mode=mode,
                            from_station=fs, to_station=ts,
                            duration_min=mins, cost=cost, note=note)
    rev = _ROUTES.get((to_code, from_code))
    if rev:
        mode, ts, fs, mins, cost, note = rev
        return IntercityLeg(from_city=a.name, to_city=b.name, mode=mode,
                            from_station=fs, to_station=ts,
                            duration_min=mins, cost=cost, note=note)
    dist = _haversine_km((a.lat, a.lng), (b.lat, b.lng))
    mins = max(45, round(dist * 1.25 / 70 * 60))       # 高速大巴约 70km/h
    cost = round(dist * 0.55)
    return IntercityLeg(
        from_city=a.name, to_city=b.name, mode="大巴/高铁（估算）",
        from_station=a.hub, to_station=b.hub, duration_min=mins, cost=float(cost),
        note=f"直线约 {dist:.0f} km，无直达收录路线，时长票价为估算，请以 12306/客运站为准")


def leg_total_minutes(leg: IntercityLeg, to_code: str) -> int:
    """跨城日在时间轴上占用的总分钟数（车程 + 缓冲）。"""
    buffer = BORDER_BUFFER_MIN if CITY_MAP[to_code].special else BUFFER_MIN
    return leg.duration_min + buffer
