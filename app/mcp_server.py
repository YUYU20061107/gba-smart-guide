"""MCP server（stdio，JSON-RPC 2.0）：让 AI Agent 直接调用本系统规划大湾区行程。

零额外依赖实现 MCP 核心方法：initialize / tools/list / tools/call / ping。
启动：python -m app.mcp_server
Claude Desktop / Cursor 配置示例见 README。
"""
from __future__ import annotations
import json, sys
from .agent_tools import (tool_data_status, tool_get_weather, tool_list_cities,
                          tool_plan_trip, tool_refresh_city, tool_search_pois)

TOOLS = [
    {"name": "list_cities", "description": "列出大湾区 9+2 城市：景点/餐厅数量、货币、主要枢纽、港澳证件提示标记。",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "plan_trip", "description": "规划大湾区旅游行程（单城或多城联游）：输入自然语言需求或结构化参数，返回多日行程、城际交通、时间轴、预算与港澳提示。",
     "inputSchema": {"type": "object", "properties": {
         "query": {"type": "string", "description": "自然语言需求，如：广深珠玩4天，预算3000，喜欢美食"},
         "city": {"type": "string", "description": "单城 code 或中文名，如 shenzhen/深圳，默认广州"},
         "cities": {"type": "array", "items": {"type": "string"},
                    "description": "多城联游城市列表（游览顺序），如 [guangzhou, shenzhen, zhuhai]"},
         "days": {"type": "integer", "minimum": 1, "maximum": 14},
         "budget": {"type": "number"}, "interests": {"type": "array", "items": {"type": "string"}},
         "rhythm": {"type": "string", "enum": ["relaxed", "normal", "intense"]},
         "transport": {"type": "string", "enum": ["walk", "transit", "driving"]},
         "theme_id": {"type": "string", "description": "主题路线 id，如 morning-tea/gba-classic/gba-food"}}}},
    {"name": "search_pois", "description": "搜索大湾区景点 POI（高德/百度/演示数据集自动降级，可指定城市）。",
     "inputSchema": {"type": "object", "properties": {
         "keyword": {"type": "string"}, "limit": {"type": "integer", "default": 20},
         "city": {"type": "string", "description": "城市 code 或中文名，默认广州"}}}},
    {"name": "refresh_city", "description": "手动刷新某城数据：实时抓取（高德/百度 API 或 OpenStreetMap Overpass）并回填本地缓存。",
     "inputSchema": {"type": "object", "properties": {
         "city": {"type": "string", "description": "城市 code 或中文名，默认广州"}}}},
    {"name": "data_status", "description": "各城数据状态：来源（live/cache/seed 三态）、条数、更新时间。",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "get_weather", "description": "查询大湾区某城市当前天气与出行提示。",
     "inputSchema": {"type": "object", "properties": {
         "city": {"type": "string", "description": "城市 code 或中文名，默认广州"}}}},
]
_HANDLERS = {"list_cities": tool_list_cities, "plan_trip": tool_plan_trip,
             "search_pois": tool_search_pois, "get_weather": tool_get_weather,
             "refresh_city": tool_refresh_city, "data_status": tool_data_status}

def handle(req: dict) -> dict | None:
    method, rid = req.get("method", ""), req.get("id")
    if rid is None:
        return None
    if method == "initialize":
        result = {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}},
                  "serverInfo": {"name": "guangzhou-smart-travel", "version": "2.0.0"}}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        params = req.get("params") or {}
        fn = _HANDLERS.get(params.get("name", ""))
        if fn is None:
            return {"jsonrpc": "2.0", "id": rid,
                    "error": {"code": -32602, "message": f"未知工具: {params.get('name')}"}}
        try:
            out = fn(**(params.get("arguments") or {}))
            result = {"content": [{"type": "text", "text": json.dumps(out, ensure_ascii=False)}],
                      "isError": False}
        except Exception as exc:
            result = {"content": [{"type": "text", "text": f"工具执行失败: {exc}"}], "isError": True}
    else:
        return {"jsonrpc": "2.0", "id": rid,
                "error": {"code": -32601, "message": f"未知方法: {method}"}}
    return {"jsonrpc": "2.0", "id": rid, "result": result}

def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            resp = handle(json.loads(line))
        except Exception as exc:
            resp = {"jsonrpc": "2.0", "id": None,
                    "error": {"code": -32700, "message": f"解析失败: {exc}"}}
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()

if __name__ == "__main__":
    main()
