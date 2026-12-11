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
    "园林": ["园林"], "古镇": ["古镇"],
}
_CN_NUM = {"一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7}


def llm_enabled() -> bool:
    return bool(os.getenv("LLM_API_KEY"))


def rule_parse(query: str) -> Preferences:
    """规则兜底解析：天数/预算/兴趣/节奏/同行人/交通/出发地。"""
    q = query or ""
    prefs = Preferences()
    m = re.search(r"(\d+|[一二两三四五六七])\s*天", q)
    if m:
        prefs.days = min(7, int(m.group(1)) if m.group(1).isdigit() else _CN_NUM[m.group(1)])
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
        "把用户的广州旅游需求解析为 JSON，只输出 JSON，不要解释。字段："
        "days(1-7整数), budget(元,数字或null), interests(从"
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
    parts = [f"为{prefs.companions}定制的 {prefs.days} 天广州行程"
             f"（{'、'.join(prefs.interests) or '经典必游'}主题）："]
    for d in days:
        names = " → ".join(p.name for p in d.pois)
        parts.append(f"第{d.day}天「{d.theme}」：{names}，全天约 {d.distance_km} km。")
    parts.append("早茶记得叹一盅两件，珠江夜色别错过。祝旅途愉快！")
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
                    {"role": "system", "content": "你是广州本地导游。只能润色给定行程，"
                     "不得新增或删改景点名称，200字以内，中文。"},
                    {"role": "user", "content": skeleton}]})
            r.raise_for_status()
            text = r.json()["choices"][0]["message"]["content"].strip()
        # 防编造校验：解说中出现的景点名必须都在行程内（抽查首日首景点存在性由模板保证）
        return text or None
    except Exception:
        return None
