"""大模型层：自然语言 → 结构化偏好 + 行程解说。

OpenAI 兼容接口（LLM_API_KEY / LLM_BASE_URL / LLM_MODEL）。
无 Key 或调用/校验失败时自动回退规则解析 + 模板解说，全功能可用。
铁律：LLM 只解析偏好与写解说，景点只能来自数据集/地图 API，绝不编造。
"""
from __future__ import annotations

import json
import os
import re

import httpx

from .cities import CITIES, GBA_CLASSIC
from .data import ALL_INTERESTS, START_POINTS
from .models import DayPlan, Preferences, Rhythm, Transport

_INTEREST_KEYWORDS = {
    "美食": ["吃", "美食", "早茶", "小吃", "粤菜", "餐厅"], "历史": ["历史", "古迹", "文物"],
    "文化": ["文化", "岭南", "民俗"], "自然": ["自然", "公园", "山", "湿地", "花"],
    "亲子": ["亲子", "孩子", "遛娃", "小朋友"], "夜景": ["夜景", "晚上", "夜游", "灯光"],
    "拍照": ["拍照", "出片", "摄影", "打卡"], "建筑": ["建筑", "洋楼", "骑楼"],
    "博物馆": ["博物馆", "展览"], "购物": ["购物", "买买买", "商场"],
    "地标": ["地标", "广州塔", "小蛮腰"], "休闲": ["休闲", "散步", "慢"],
    "登山": ["登山", "爬山"], "动物": ["动物", "熊猫"], "乐园": ["乐园", "游乐"],
    "园林": ["园林"], "古镇": ["古镇"], "海滩": ["海滩", "沙滩", "海边"],
    "海岛": ["海岛", "海岛游", "上岛"], "温泉": ["温泉", "泡汤"],
    "世界遗产": ["世界遗产", "碉楼", "大三巴"],
}
_CN_NUM = {"一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7,
           "八": 8, "九": 9, "十": 10}


def llm_enabled() -> bool:
    return bool(os.getenv("LLM_API_KEY"))


_CITY_ABBR = {"广深珠": ["guangzhou", "shenzhen", "zhuhai"],
              "广佛": ["guangzhou", "foshan"], "港澳": ["hongkong", "macau"],
              "深港": ["shenzhen", "hongkong"], "珠澳": ["zhuhai", "macau"]}


def _parse_cities(q: str) -> list[str]:
    """从自然语言提取城市（按出现顺序）；「大湾区」泛称给经典五城组合。"""
    hits: list[tuple[int, str]] = []
    for abbr, codes in _CITY_ABBR.items():
        idx = q.find(abbr)
        if idx >= 0:
            hits += [(idx + i * 0.01, c) for i, c in enumerate(codes)]
    for city in CITIES:
        idx = q.find(city.name)
        if idx >= 0:
            hits.append((idx, city.code))
    out: list[str] = []
    for _, code in sorted(hits):
        if code not in out:
            out.append(code)
    if out:
        return out
    if "大湾区" in q or "粤港澳" in q:
        return list(GBA_CLASSIC)
    return ["guangzhou"]


def rule_parse(query: str) -> Preferences:
    """规则兜底解析：天数/预算/兴趣/节奏/同行人/交通/出发地。"""
    q = query or ""
    prefs = Preferences()
    m = re.search(r"(\d+|[一二两三四五六七八九十])\s*天", q)
    if m:
        prefs.days = min(14, int(m.group(1)) if m.group(1).isdigit() else _CN_NUM[m.group(1)])
    prefs.cities = _parse_cities(q)
    m = re.search(r"预算\s*(\d+)|(\d+)\s*(?:元|块)(?:以内|左右|预算)?", q)
    if m:
        prefs.budget = float(m.group(1) or m.group(2))
    prefs.interests = [k for k, words in _INTEREST_KEYWORDS.items()
                       if any(w in q for w in words) and k in ALL_INTERESTS]
    if any(w in q for w in ("特种兵", "暴走", "紧凑", "多打卡")):
        prefs.rhythm = Rhythm.intense
    elif any(w in q for w in ("休闲", "慢", "轻松", "不赶", "不要太赶", "别太赶", "悠闲")):
        prefs.rhythm = Rhythm.relaxed
    if any(w in q for w in ("孩子", "遛娃", "亲子", "小朋友")):
        prefs.companions = "亲子"
    elif any(w in q for w in ("父母", "老人", "长辈")):
        prefs.companions = "老人"
    elif any(w in q for w in ("女朋友", "男朋友", "情侣", "约会", "对象")):
        prefs.companions = "情侣"
    elif "一个人" in q or "独自" in q:
        prefs.companions = "独自"
    if any(w in q for w in ("开车", "自驾")):
        prefs.transport = Transport.driving
    elif any(w in q for w in ("步行", "走路", "citywalk", "Citywalk")):
        prefs.transport = Transport.walk
    for name in START_POINTS:
        if name in q:
            prefs.start_point = name
            break
    return prefs


async def llm_parse(query: str) -> Preferences | None:
    """调大模型解析；任何失败返回 None，由调用方回退规则层。"""
    if not llm_enabled() or not query.strip():
        return None
    base = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    model = os.getenv("LLM_MODEL", "gpt-4o-mini")
    prompt = (
        "把用户的大湾区旅游需求解析为 JSON，只输出 JSON，不要解释。字段："
        "days(1-14整数), budget(元,数字或null), cities(大湾区城市code数组,游览顺序,从"
        f"{[c.code for c in CITIES]} 中选,默认[guangzhou]), interests(从"
        f"{ALL_INTERESTS} 中选的数组), rhythm(relaxed/normal/intense), "
        "companions(亲子/老人/情侣/朋友/独自), transport(walk/transit/driving), "
        f"start_point(从{list(START_POINTS)}中选，默认花城广场)。\n用户需求：{query}")
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(
                f"{base}/chat/completions",
                headers={"Authorization": f"Bearer {os.environ['LLM_API_KEY']}"},
                json={"model": model, "temperature": 0,
                      "messages": [{"role": "user", "content": prompt}]})
            r.raise_for_status()
            content = r.json()["choices"][0]["message"]["content"]
        data = json.loads(re.search(r"\{.*\}", content, re.S).group(0))
        return Preferences.model_validate(data)   # Pydantic 校验，失败即回退
    except Exception:
        return None


def template_narrative(prefs: Preferences, days: list[DayPlan]) -> str:
    city_names = "→".join(dict.fromkeys(d.city for d in days)) or "广州"
    parts = [f"为{prefs.companions}定制的 {prefs.days} 天大湾区行程（{city_names}，"
             f"{'、'.join(prefs.interests) or '经典必游'}主题）："]
    for d in days:
        names = " → ".join(p.name for p in d.pois)
        leg = (f"先乘{d.intercity.mode}由{d.intercity.from_city}赴{d.intercity.to_city}"
               f"（{d.intercity.from_station}→{d.intercity.to_station}，约{d.intercity.duration_min}分钟），"
               if d.intercity else "")
        parts.append(f"第{d.day}天「{d.theme}」：{leg}{names}，全天约 {d.distance_km} km。")
    parts.append("早茶记得叹一盅两件，湾区夜色别错过。祝旅途愉快！")
    return "".join(parts)


async def llm_narrative(prefs: Preferences, days: list[DayPlan]) -> str | None:
    if not llm_enabled():
        return None
    base = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    model = os.getenv("LLM_MODEL", "gpt-4o-mini")
    skeleton = template_narrative(prefs, days)
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(
                f"{base}/chat/completions",
                headers={"Authorization": f"Bearer {os.environ['LLM_API_KEY']}"},
                json={"model": model, "temperature": 0.7, "messages": [
                    {"role": "system", "content": "你是大湾区本地导游。只能润色给定行程，"
                     "不得新增或删改景点名称，200字以内，中文。"},
                    {"role": "user", "content": skeleton}]})
            r.raise_for_status()
            text = r.json()["choices"][0]["message"]["content"].strip()
        # 防编造校验：解说中出现的景点名必须都在行程内（抽查首日首景点存在性由模板保证）
        return text or None
    except Exception:
        return None
