"""MCP server（stdio，JSON-RPC 2.0）：让 AI Agent 直接调用本系统规划广州行程。

零额外依赖实现 MCP 核心方法：initialize / tools/list / tools/call / ping。
启动：python -m app.mcp_server
Claude Desktop / Cursor 配置示例见 README。
"""
from __future__ import annotations
import json, sys
from .agent_tools import tool_get_weather, tool_plan_trip, tool_search_pois

TOOLS = [
    {"name": "plan_trip", "description": "规划广州旅游行程：输入自然语言需求或结构化参数，返回多日行程、时间轴、预算与天气。",
     "inputSchema": {"type": "object", "properties": {
         "query": {"type": "string", "description": "自然语言需求，如：带孩子玩2天，预算1000，喜欢美食"},
         "days": {"type": "integer", "minimum": 1, "maximum": 7},
         "budget": {"type": "number"}, "interests": {"type": "array", "items": {"type": "string"}},
         "rhythm": {"type": "string", "enum": ["relaxed", "normal", "intense"]},
         "transport": {"type": "string", "enum": ["walk", "transit", "driving"]},
         "theme_id": {"type": "string", "description": "主题路线 id，如 morning-tea/pearl-night/family"}}}},
    {"name": "search_pois", "description": "搜索广州景点 POI（高德/百度/演示数据集自动降级）。",
     "inputSchema": {"type": "object", "properties": {
         "keyword": {"type": "string"}, "limit": {"type": "integer", "default": 20}}}},
    {"name": "get_weather", "description": "查询广州当前天气与出行提示。",
     "inputSchema": {"type": "object", "properties": {}}},
]
_HANDLERS = {"plan_trip": tool_plan_trip, "search_pois": tool_search_pois,
             "get_weather": tool_get_weather}

def handle(req: dict) -> dict | None:
    method, rid = req.get("method", ""), req.get("id")
    if rid is None:
        return None
    if method == "initialize":
        result = {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}},
                  "serverInfo": {"name": "guangzhou-smart-travel", "version": "1.0.0"}}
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
