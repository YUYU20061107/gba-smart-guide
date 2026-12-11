# 大湾区智能导游

> v2.0：由「广州智能旅游路线推荐系统」扩建为粤港澳大湾区 9+2（广州默认城市，仓库名 gba-smart-guide）

> 基于主流地图软件（高德 / 百度双地图 API）与大模型的大湾区智能旅行推荐——**Agent 原生**：
> 人可以在网页上玩，AI Agent 可以通过 MCP 直接调用它规划行程。

![Python](https://img.shields.io/badge/Python-3.11+-blue) ![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-009688) ![License](https://img.shields.io/badge/License-MIT-green) ![Tests](https://img.shields.io/badge/tests-69%20passed-brightgreen) ![Version](https://img.shields.io/badge/version-2.0.0-blue)

**零配置可跑、数据实时采集**：不填任何 Key，`uvicorn` 一条命令启动，爬虫从 OpenStreetMap Overpass 实时抓取各城市景点/餐厅并缓存到本地 SQLite；无外网时自动降级到内置种子数据（每城少量代表景点，保证离线可演示）。填上高德 / 百度 Key 后优先走地图 API 通道。

**覆盖城市**：粤港澳大湾区 9+2——广州（默认）· 深圳 · 珠海 · 佛山 · 惠州 · 东莞 · 中山 · 江门 · 肇庆 · 香港 · 澳门。

## 功能矩阵

| 功能 | 说明 | 演示模式 |
|---|---|---|
| 自然语言规划 | 「广深珠玩4天，预算3000，喜欢美食」→ 结构化行程（自动识别城市） | ✅ 规则解析兜底 |
| 多城联游 | 城市多选，天数自动分配，跨城日插入城际交通（高铁/城际/大巴/轮渡/港珠澳大桥金巴）并预留时间与预算 | ✅ |
| 实时爬虫+缓存 | Overpass/高德/百度三通道采集，SQLite 缓存带 TTL，数据来源三态标注（实时/缓存/种子），手动刷新端点 | ✅ Overpass 免费源 |
| 港澳特别提示 | 通行证/签注提醒（只提示不代办）、港币/澳门币本币标价、预算折算人民币 | ✅ |
| 大模型解析+解说 | OpenAI 兼容接口，Pydantic 校验，防编造景点 | ✅ 模板兜底 |
| 双地图服务商 | 高德 / 百度统一抽象，auto 自动降级 | ✅ 内置数据集 |
| 双源交叉验证 | 同一 POI 高德×百度坐标偏差 >200m 标存疑 | 需双 Key |
| 坐标系转换 | WGS-84 ↔ GCJ-02 ↔ BD-09 三向，境外直通 | ✅ |
| 底图切换 | 高德瓦片 / 百度瓦片 / OSM，标记坐标随底图转换 | ✅ |
| 主题路线库 | 广州 8 条（早茶/珠江夜游/亲子/情侣/摄影/历史/雨天/特种兵）+ 大湾区 7 条（岭南文化/海岸/美食/科技/世界遗产/温泉/广深珠港澳经典） | ✅ |
| 美食层 | 餐厅数据实时采集（Overpass amenity=restaurant），按城市+地理就近插入午/晚餐；种子兜底含老字号 | ✅ |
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
| **MCP Server** | stdio 工具 list_cities / plan_trip（支持 cities 跨城）/ search_pois / get_weather | ✅ |
| **CLI** | `python -m app.cli plan --cities 广州,深圳,珠海 --days 4` | ✅ |
| 导出 | Markdown 行程单 / JSON / PNG | ✅ |

## 与同类期末项目的区别

普通期末大作业通常是「调一个地图 API + 静态页面展示」。本项目多做的是：

1. **双服务商架构 + 数据质量**：高德与百度统一抽象、自动降级、双源交叉验证存疑标记——把「数据可不可信」做成显式特性。
2. **坐标系工程**：三系转换是国内地图开发的真实深水区，本项目写扎实并有已知坐标对测试。
3. **Agent 原生**：附带 MCP server，任何支持 MCP 的 AI 助手都能把本系统当工具调用；同时有 CLI。
4. **无 Key 全功能**：演示模式不是阉割版，规划引擎、美食层、天气感知、拥挤度全部真实运行。
5. **大模型防编造**：LLM 只解析偏好与润色解说，景点只能来自数据集/API，输出经 Pydantic 校验、失败回退规则层。
6. **工程化**：58 个测试、CI、Docker、PWA、双语、无障碍筛选。
7. **大湾区联游工程**：城际交通库（枢纽/方式/时长/票价，含深中通道、港珠澳大桥金巴）、跨城日时间预留、港澳证件与货币折算——把「跨城怎么走、证件怎么办」做成显式数据。
8. **数据不写死**：景点/餐厅由爬虫实时采集 + 缓存供给，手工数据只保留每城少量种子兜底；每份行程标注数据来源与抓取时间。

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
        CRAWLER[爬虫采集<br/>Overpass/高德/百度] --> CACHE[SQLite缓存<br/>TTL 24h] --> SEED[种子兜底<br/>每城少量]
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
python -m app.cli cities
python -m app.cli plan --cities 广州,深圳,珠海 --days 4 --budget 3000
python -m app.cli plan --query "广深珠玩4天，预算3000，不要太赶"
python -m app.cli plan --theme gba-classic
python -m app.cli themes
python -m app.cli search 大三巴 --city 澳门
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

工具：`list_cities`（大湾区 9+2 清单）、`plan_trip`（自然语言或结构化参数，支持 `city`/`cities` 跨城联游 → 多日行程+城际交通+预算+港澳提示）、
`search_pois`（按城市景点搜索，服务商自动降级）、`get_weather`（按城市天气）。

## 环境变量

| 变量 | 说明 | 必填 |
|---|---|---|
| `MAP_PROVIDER` | `auto`（高德→百度→演示降级）/ `amap` / `baidu` / `demo` | 否，默认 auto |
| `AMAP_API_KEY` | 高德 Web 服务 Key（lbs.amap.com 申请） | 否 |
| `BAIDU_API_KEY` | 百度地图 Web 服务 Key（lbsyun.baidu.com 申请） | 否 |
| `LLM_API_KEY` | 大模型 Key（OpenAI 兼容） | 否 |
| `LLM_BASE_URL` | 大模型接口地址，默认 `https://api.openai.com/v1` | 否 |
| `LLM_MODEL` | 模型名，默认 `gpt-4o-mini` | 否 |
| `DATA_MODE` | `auto`（实时→缓存→种子）/ `seed`（强制离线种子） | 否，默认 auto |
| `DATA_CACHE_TTL_SEC` | 缓存有效期（秒） | 否，默认 86400 |
| `DATA_CACHE_PATH` | SQLite 缓存库路径 | 否，默认 `data_cache.sqlite3` |
| `OVERPASS_URL` | Overpass 接口地址（可换镜像） | 否 |

## 数据架构（爬虫 + 缓存 + 种子兜底）

规划引擎不消费写死的数据集，统一经数据层（`app/datalayer.py`）取数，每城每类（景点/餐厅）独立走降级链：

1. **缓存新鲜**（SQLite，默认 TTL 24 小时）→ 直接读缓存，标注 `cache` + 原始来源与抓取时间；
2. **缓存过期 / 未命中** → 实时抓取并回填缓存，标注 `live`：
   - 配了高德/百度 Key → 先走地图 Web 服务 API（景点）；
   - 无 Key 或地图 API 失败 → **OpenStreetMap Overpass API**（公开免费接口，查 `tourism=attraction/museum/...` 与 `amenity=restaurant`），默认实时源；
3. **实时失败** → 有过期缓存用过期缓存，没有则用内置**种子数据**（每城 8 个代表景点 + 3 家餐厅，广州 14+4），标注 `seed`。

前端行程卡与 API 响应（`data_sources`）逐城标注三态来源与更新时间；`POST /api/refresh?city=深圳` 手动刷新某城，`GET /api/data-status` 查看各城来源/条数/更新时间。

**合规说明**：
- OpenStreetMap 数据遵循 **ODbL** 许可，使用须署名 © OpenStreetMap contributors；Overpass 请求带可识别 User-Agent、请求间隔限速（默认 ≥2 秒）、结果缓存 24 小时，不做高频抓取。
- 高德/百度通道需用户自备 Key（`.env` 配置），遵守各平台服务条款与配额；本仓库不含任何真实 Key。
- 种子数据坐标为近似值、门票/人均为参考价；港澳门票与餐饮以本币标价，预算按约 1 HK$ ≈ ¥0.92、1 MOP$ ≈ ¥0.89 折算人民币；赴港澳需港澳通行证与有效签注，本系统只提示、不代办。
- 百度底图为 BD-09 坐标转换近似对齐，个别位置可能有数十米偏差；高德底图（GCJ-02）与内部数据同系。OSM 内地坐标（WGS-84）入库时转 GCJ-02，港澳保持 WGS-84。

## API 文档

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/health` | 状态、当前服务商与降级说明、LLM 是否启用 |
| GET | `/api/cities` | 大湾区 9+2 城市清单（景点/餐厅数、货币、枢纽） |
| POST | `/api/plan` | 生成行程（自然语言/结构化/主题/筛选/双源验证，支持 `city`/`cities` 跨城） |
| GET | `/api/pois?keyword=&limit=&city=` | 按城市景点（缓存/实时/种子三态标注） |
| POST | `/api/refresh?city=` | 手动刷新某城数据（实时抓取回填缓存） |
| GET | `/api/data-status` | 各城数据来源、条数、更新时间 |
| GET | `/api/weather?city=` | 按城市天气 |
| GET | `/api/themes` | 主题路线库 |
| GET | `/api/foods?city=` | 美食数据集（可按城市过滤） |
| GET | `/api/events?month=` | 年度活动日历 |
| GET | `/api/share/decode?code=` | 分享编码解码 |

启动后访问 `/docs` 查看交互式 OpenAPI 文档。

`POST /api/plan` 示例：

```json
{"cities": ["广州", "深圳", "珠海"], "days": 4, "budget": 3000,
 "interests": ["美食", "海滩"], "cross_validate": false}
```

## 测试

```bash
pip install -r requirements-dev.txt
python -m pytest tests/ -q   # 69 个用例：引擎/坐标/降级/主题/天气/拥挤/分享/CLI/MCP + 大湾区 + 爬虫/缓存/降级链（录制样本，不依赖网络）
```

## 截图

<!-- 截图占位：运行后截取主界面（地图+时间轴）放 docs/screenshot.png 并在此引用 -->

*（截图占位：`docs/screenshot.png`，本地运行后补充）*

## Roadmap

- [ ] 真实路网折线（高德/百度 direction polyline 解码绘制）
- [ ] 酒店选址优化（按行程质心推荐住宿区）
- [ ] 实时拥挤度接入（景区预约余量）
- [ ] 行程协同编辑（多人投票选景点）
- [x] 大湾区 9+2 城市数据集与跨城联游（v2.0）
- [ ] MCP Streamable HTTP 传输

## License

MIT © 2026 Huangyu Rao
