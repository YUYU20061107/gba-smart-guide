"""CLI：python -m app.cli plan --days 2 --interests 美食,历史"""
from __future__ import annotations
import argparse, json
from .agent_tools import tool_get_weather, tool_plan_trip, tool_search_pois
from .themes import THEMES

def render_markdown(plan: dict) -> str:
    lines = ["# 广州智能旅游行程", "", plan["narrative"], "",
             f"天气：{plan['weather']['condition']} {plan['weather']['temp_low']}~{plan['weather']['temp_high']}℃"
             f"（{plan['weather']['tip']}）", ""]
    for d in plan["days"]:
        lines.append(f"## 第{d['day']}天 · {d['theme']}（约{d['distance_km']} km，¥{d['cost']:.0f}）")
        for it in d["timeline"]:
            extra = f" 〔拥挤:{it['crowd']}〕" if it.get("crowd") else ""
            lines.append(f"- {it['start']}–{it['end']} **{it['title']}**{extra} {it['detail']}")
        lines.append("")
    b = plan["budget"]
    lines.append(f"**预算合计 ¥{b['total']:.0f}**（门票 ¥{b['tickets']:.0f} / 交通 ¥{b['transport']:.0f} / 餐饮 ¥{b['meals']:.0f}）")
    return "\n".join(lines)

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="guangzhou-travel", description="广州智能旅游路线推荐系统 CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan", help="生成行程（Markdown）")
    p.add_argument("--query", default=""); p.add_argument("--days", type=int)
    p.add_argument("--budget", type=float); p.add_argument("--interests", default="")
    p.add_argument("--rhythm", choices=["relaxed", "normal", "intense"])
    p.add_argument("--transport", choices=["walk", "transit", "driving"])
    p.add_argument("--theme", dest="theme_id")
    p.add_argument("--json", action="store_true", help="输出 JSON 而非 Markdown")
    s = sub.add_parser("search", help="搜索景点"); s.add_argument("keyword", nargs="?", default="")
    sub.add_parser("weather", help="查天气")
    sub.add_parser("themes", help="列主题路线")
    args = parser.parse_args(argv)
    if args.cmd == "plan":
        plan = tool_plan_trip(query=args.query, days=args.days, budget=args.budget,
                              interests=[x for x in args.interests.split(",") if x] or None,
                              rhythm=args.rhythm, transport=args.transport, theme_id=args.theme_id)
        print(json.dumps(plan, ensure_ascii=False, indent=2) if args.json else render_markdown(plan))
    elif args.cmd == "search":
        for poi in tool_search_pois(args.keyword)["pois"]:
            print(f"{poi['name']}（{poi['district']}）★{poi['rating']} {poi.get('metro','')}")
    elif args.cmd == "weather":
        print(json.dumps(tool_get_weather(), ensure_ascii=False, indent=2))
    elif args.cmd == "themes":
        for t in THEMES:
            print(f"{t.id}\t{t.name}\t{t.description}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
