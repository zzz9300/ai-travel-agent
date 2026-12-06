# 智能出行 Agent · LangGraph 多Agent行程规划

一句话介绍：输入「去哪、玩几天、喜欢什么」，三个 Agent 协作调用高德地图与和风天气真实 API，产出考虑天气与地理动线的逐日行程。

## 功能

- **多轮需求澄清**：缺目的地或天数时单句追问，补全后自动继续，槽位跨轮记忆
- **真实数据**：高德 Web 服务搜索景点（名称/地址/坐标/评分），和风天气未来 7 天预报
- **天气感知规划**：降雨天优先室内景点或给出避雨/带伞提示
- **动线合理**：同一天景点坐标就近、评分高优先、每天 2-3 个分上午/下午/晚上
- **过程透明**：每轮展示三个 Agent 的工作轨迹（槽位、工具调用、规划结果）
- **网页交互**：聊天面板 + 逐日行程卡片 + 出行提示，支持新对话重置

## 架构

```
用户输入
   │
   ▼
┌──────────────────┐  缺槽位 → 追问用户（条件边直达 END）
│ ① 需求分析 Agent   │  提取 destination / days / preferences / start_date
└──────────────────┘
   │ 槽位齐全
   ▼
┌──────────────────┐  LangGraph prebuilt ReAct 子图，自主决定工具调用：
│ ② 信息收集 Agent   │  attraction_search（高德 POI）/ weather_forecast（和风 7 天）
└──────────────────┘
   │
   ▼
┌──────────────────┐  结合槽位 + 景点 + 天气生成逐日行程 JSON
│ ③ 行程规划 Agent   │
└──────────────────┘
   │
   ▼
FastAPI /api/chat → 网页渲染行程卡片
```

外层为 LangGraph `StateGraph`：共享状态（槽位/景点/天气/行程/轨迹）+ 条件边 + `MemorySaver` checkpointer 按 thread_id 保存多轮会话。

## 技术栈

| 层 | 选型 |
|---|---|
| 编排 | LangGraph StateGraph + prebuilt create_react_agent |
| 模型 | 阿里云百炼 qwen-plus（OpenAI 兼容接口） |
| 工具 | 高德开放平台 Web 服务、和风天气 API |
| 后端 | FastAPI |
| 前端 | 原生 HTML/CSS/JS（无构建步骤） |

## 快速开始

```bash
git clone https://github.com/zzz9300/ai-travel-agent.git
cd ai-travel-agent
python -m venv .venv
.venv\Scripts\activate          # Windows；macOS/Linux 用 source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env          # Windows；macOS/Linux 用 cp
```

编辑 `.env` 填三个 Key：

| 变量 | 获取地址 | 注意 |
|---|---|---|
| DASHSCOPE_API_KEY | 阿里云百炼控制台 | OpenAI 兼容接口 |
| AMAP_API_KEY | lbs.amap.com 控制台 | 添加 Key 时服务平台选「Web服务」 |
| QWEATHER_API_KEY / QWEATHER_API_HOST | dev.qweather.com 控制台 | 免费订阅；Host 为专属域名，不带 https:// |

自检与启动：

```bash
python scripts/check_api.py     # 三个 API 连通性自检，全 OK 再继续
python server.py                # 启动后浏览器打开 http://127.0.0.1:8000
```

命令行玩法（可选）：`python scripts/chat_cli.py`

## 项目结构

```
agents/graph.py        三 Agent 编排（StateGraph、条件边、checkpointer）
tools/amap.py          高德景点搜索工具
tools/weather.py       和风天气工具（城市名→LocationID→7天预报）
scripts/check_api.py   三 API 连通性自检
scripts/chat_cli.py    命令行多轮对话验证
server.py              FastAPI 入口（/api/chat + 静态页面）
static/                网页前端
config.py              .env 配置加载
```

## 设计要点

- **分工而非单体**：需求分析只做槽位提取与追问，信息收集只跑工具，规划只做组合生成；每个 Agent 的 prompt 与失败模式独立可控
- **工具失败可读**：工具出错返回 `{"error": 原因}` 而非抛异常，信息收集 Agent 能据此换关键词重试
- **追问走条件边**：槽位不全时图直接结束本轮，不浪费工具调用与规划 tokens
- **多轮记忆**：MemorySaver 按 thread_id 持久化状态，追问补全后无需重复已给信息
- **轨迹可审计**：trace 记录每轮槽位、工具调用序列与规划成败，前端折叠展示

## 已知边界

- 天气预报仅未来 7 天，超出范围的 start_date 无法匹配真实天气
- 景点评分来自高德 biz_ext，部分 POI 无评分
- 不含交通换乘与预算估算（本期范围仅行程规划）

## 许可

仅供学习参考。