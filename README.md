# 广州智能旅游路线推荐系统

> 基于大模型与高德 / 百度双地图 API 的广州智能旅游路线推荐——**Agent 原生**：
> 人可以在网页上玩，AI Agent 可以通过 MCP 直接调用它规划行程。

![Python](https://img.shields.io/badge/Python-3.11+-blue) ![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-009688) ![License](https://img.shields.io/badge/License-MIT-green) ![Tests](https://img.shields.io/badge/tests-39%20passed-brightgreen)

**零配置可跑**：不填任何 Key，`uvicorn` 一条命令启动，自动进入演示模式（内置 43 个广州真实景点 + 24 家老字号餐厅 + 模拟天气），全部功能可用。填上高德 / 百度 / 大模型 Key 后自动升级为真实数据。

## 功能矩阵

| 功能 | 说明 | 演示模式 |
|---|---|---|
| 自然语言规划 | 「带孩子玩2天，预算1000，喜欢美食」→ 结构化行程 | ✅ 规则解析兜底 |
| 大模型解析+解说 | OpenAI 兼容接口，Pydantic 校验，防编造景点 | ✅ 模板兜底 |
| 双地图服务商 | 高德 / 百度统一抽象，auto 自动降级 | ✅ 内置数据集 |
| 双源交叉验证 | 同一 POI 高德×百度坐标偏差 >200m 标存疑 | 需双 Key |
| 坐标系转换 | WGS-84 ↔ GCJ-02 ↔ BD-09 三向，境外直通 | ✅ |
| 底图切换 | 高德瓦片 / 百度瓦片 / OSM，标记坐标随底图转换 | ✅ |
| 主题路线库 | 早茶线、珠江夜游、亲子、情侣、摄影、历史、雨天室内、特种兵 | ✅ |
| 美食层 | 24 家老字号按地理就近插入午/晚餐，含人均与招牌 | ✅ |
| 天气感知 | 雨天优先室内、酷暑避正午户外 | ✅ 模拟天气 |
| 拥挤度错峰 | 时段×周末×节假日拥挤模型，卡片显示等级 | ✅ |
| 规划引擎 | 打分筛选 → 地理聚类分日 → 最近邻+2-opt → 时间轴 → 预算 | ✅ |
| 分享链接 | 行程编码进 URL，无需后端存储 | ✅ |
| 图片行程卡 | 前端 Canvas 绘制 PNG 下载 | ✅ |
| 收藏与对比 | localStorage 收藏景点、多套行程并排对比 | ✅ |
| 中英双语 | i18n 字典切换，景点含英文名 | ✅ |
| PWA | manifest + service worker，离线看已生成行程 | ✅ |
| 友好筛选 | 无障碍 / 推车友好 / 宠物友好标记与过滤 | ✅ |
| 活动日历 | 花市、广交会、龙舟、灯光节、马拉松月份表命中提示 | ✅ |
| 地铁信息 | 每景点最近地铁站+线路 | ✅ |
| **MCP Server** | stdio 工具 plan_trip / search_pois / get_weather | ✅ |
| **CLI** | `python -m app.cli plan --days 2 --interests 美食,历史` | ✅ |
| 导出 | Markdown 行程单 / JSON / PNG | ✅ |

## 与同类期末项目的区别

普通期末大作业通常是「调一个地图 API + 静态页面展示」。本项目多做的是：

1. **双服务商架构 + 数据质量**：高德与百度统一抽象、自动降级、双源交叉验证存疑标记——把「数据可不可信」做成显式特性。
2. **坐标系工程**：三系转换是国内地图开发的真实深水区，本项目写扎实并有已知坐标对测试。
3. **Agent 原生**：附带 MCP server，任何支持 MCP 的 AI 助手都能把本系统当工具调用；同时有 CLI。
4. **无 Key 全功能**：演示模式不是阉割版，规划引擎、美食层、天气感知、拥挤度全部真实运行。
5. **大模型防编造**：LLM 只解析偏好与润色解说，景点只能来自数据集/API，输出经 Pydantic 校验、失败回退规则层。
6. **工程化**：39 个测试、CI、Docker、PWA、双语、无障碍筛选。

## 架构

```mermaid
flowchart TB
    subgraph 前端
        WEB[网页 Leaflet 地图<br/>高德/百度/OSM 底图切换]
        PWA[PWA 离线]
    end
    subgraph 接入层
        API[FastAPI REST]
        MCP[MCP Server stdio]
        CLI[CLI]
    end
    subgraph 核心
        LLM[大模型层<br/>解析+解说/规则兜底]
        PLAN[规划引擎<br/>筛选·聚类·2-opt·时间轴·预算]
        COORD[坐标转换<br/>WGS84/GCJ02/BD09]
    end
    subgraph 地图服务商抽象
        AMAP[高德 API]
        BAIDU[百度 API]
        DEMO[演示数据集<br/>43景点+24餐厅]
    end
    WEB --> API
    PWA --> WEB
    API --> LLM --> PLAN
    MCP --> PLAN
    CLI --> PLAN
    PLAN --> AMAP & BAIDU & DEMO
    AMAP & BAIDU -.-> COORD
```

## 快速开始

```bash
git clone <本仓库地址>
cd guangzhou-smart-travel
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
# 打开 http://127.0.0.1:8000 —— 无 Key 即演示模式，全功能可用
```

Docker：

```bash
cp .env.example .env   # 按需填 Key，可全空
docker compose up --build
```

CLI：

```bash
python -m app.cli plan --days 2 --interests 美食,历史
python -m app.cli plan --query "带孩子玩2天，预算1000，不要太赶"
python -m app.cli themes
python -m app.cli search 广州塔
```

## MCP 接入（Agent 原生）

启动：`python -m app.mcp_server`（stdio，零额外依赖实现 MCP 核心协议）。

Claude Desktop / Cursor 等 MCP 客户端配置示例：

```json
{
  "mcpServers": {
    "guangzhou-travel": {
      "command": "python",
      "args": ["-m", "app.mcp_server"],
      "cwd": "/path/to/guangzhou-smart-travel"
    }
  }
}
```

工具：`plan_trip`（自然语言或结构化参数 → 多日行程+预算+天气）、
`search_pois`（景点搜索，服务商自动降级）、`get_weather`（广州天气）。

## 环境变量

| 变量 | 说明 | 必填 |
|---|---|---|
| `MAP_PROVIDER` | `auto`（高德→百度→演示降级）/ `amap` / `baidu` / `demo` | 否，默认 auto |
| `AMAP_API_KEY` | 高德 Web 服务 Key（lbs.amap.com 申请） | 否 |
| `BAIDU_API_KEY` | 百度地图 Web 服务 Key（lbsyun.baidu.com 申请） | 否 |
| `LLM_API_KEY` | 大模型 Key（OpenAI 兼容） | 否 |
| `LLM_BASE_URL` | 大模型接口地址，默认 `https://api.openai.com/v1` | 否 |
| `LLM_MODEL` | 模型名，默认 `gpt-4o-mini` | 否 |

## 演示模式说明

无地图 Key 时：景点用内置 43 个广州真实景点（经纬度、类别、评分、时长、门票、简介、开放时间、英文名、地铁站、友好标记），
路线距离用 Haversine 估算，天气按日期确定性模拟。界面顶部徽章明确标注「演示模式 · demo」。
配置任一地图 Key 后自动切换真实 POI/天气；双 Key 齐备可开启双源交叉验证。

> 百度底图说明：百度瓦片使用其私有投影，本项目以 BD-09 坐标转换后的标记点近似对齐，
> 个别位置可能有数十米偏差；高德底图（GCJ-02）与内部数据同系，完全对齐。

## API 文档

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/health` | 状态、当前服务商与降级说明、LLM 是否启用 |
| POST | `/api/plan` | 生成行程（自然语言/结构化/主题/筛选/双源验证） |
| GET | `/api/pois?keyword=&limit=` | 景点搜索 |
| GET | `/api/weather` | 广州天气 |
| GET | `/api/themes` | 主题路线库 |
| GET | `/api/foods` | 美食数据集 |
| GET | `/api/events?month=` | 年度活动日历 |
| GET | `/api/share/decode?code=` | 分享编码解码 |

启动后访问 `/docs` 查看交互式 OpenAPI 文档。

`POST /api/plan` 示例：

```json
{"query": "带孩子玩2天，预算1000，喜欢美食和夜景，不要太赶",
 "theme_id": null, "cross_validate": false, "stroller_only": true}
```

## 测试

```bash
pip install -r requirements-dev.txt
python -m pytest tests/ -q   # 39 个用例：引擎/坐标/降级/主题/天气/拥挤/分享/CLI/MCP
```

## 截图

<!-- 截图占位：运行后截取主界面（地图+时间轴）放 docs/screenshot.png 并在此引用 -->

*（截图占位：`docs/screenshot.png`，本地运行后补充）*

## Roadmap

- [ ] 真实路网折线（高德/百度 direction polyline 解码绘制）
- [ ] 酒店选址优化（按行程质心推荐住宿区）
- [ ] 实时拥挤度接入（景区预约余量）
- [ ] 行程协同编辑（多人投票选景点）
- [ ] 更多城市数据集（深圳、佛山、珠海大湾区联游）
- [ ] MCP Streamable HTTP 传输

## License

MIT © 2026 Huangyu Rao
