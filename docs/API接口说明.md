# API 接口说明

本文档面向前端同学，说明第一周后端最小 Demo 的接口使用方式。

当前后端主要服务 AI 基建产业链知识图谱网页 Demo，包括图谱展示、节点详情、关键词搜索、第一周规则版问答和第二周 Agent 问答接口。当前版本暂时不接入真实大模型，也不使用 LangChain、Neo4j 或向量数据库。

## 1. 后端启动方式

在项目根目录执行：

```bash
cd ai-infra-knowledge-agent
python3 -m pip install -r backend/requirements.txt
python3 -m uvicorn backend.app:app --host 127.0.0.1 --port 8000 --reload
```

启动成功后，后端地址为：

```text
http://127.0.0.1:8000
```

FastAPI 自动生成的接口文档地址：

```text
http://127.0.0.1:8000/docs
```

## 2. 接口总览

| 接口 | 用途 | 前端使用场景 |
|---|---|---|
| `GET /api/health` | 检查后端服务是否正常，并返回当前图谱数据数量 | 页面初始化时检查后端是否可用，或调试联通性 |
| `GET /api/graph` | 返回完整知识图谱数据 | 前端绘制产业链图谱、分层展示节点和关系 |
| `GET /api/node/{node_id}` | 返回单个节点详情、上下游节点、相关关系和证据 | 用户点击图谱节点后展示详情面板 |
| `GET /api/search?q=关键词` | 按关键词搜索节点、关系和证据 | 搜索框、筛选入口、快速定位节点 |
| `POST /api/ask` | 第一周规则版问答接口，基于关键词匹配图谱数据 | 页面中的简单问答框或兜底问答 |
| `POST /api/agent` | 第二周 Agent 问答接口，按统一 Agent 输出格式返回 | 第二周 Agent 联调、结构化问答、后续接真实大模型 |

## 3. GET /api/health

### 用途

检查后端服务是否正常启动，并返回当前图谱中的节点、关系和证据数量。

### 请求方式

```text
GET /api/health
```

### 示例请求

```bash
curl http://127.0.0.1:8000/api/health
```

### 示例返回

```json
{
  "status": "ok",
  "node_count": 6,
  "edge_count": 5,
  "evidence_count": 3
}
```

### 返回字段说明

| 字段 | 含义 |
|---|---|
| `status` | 后端状态，正常时为 `ok` |
| `node_count` | 当前图谱节点数量 |
| `edge_count` | 当前图谱关系数量 |
| `evidence_count` | 当前证据数量 |

## 4. GET /api/graph

### 用途

这是前端画知识图谱的核心接口。后端会从 `backend/data/graph.json` 读取数据，并返回规范化后的图谱结构。

### 请求方式

```text
GET /api/graph
```

### 示例请求

```bash
curl http://127.0.0.1:8000/api/graph
```

### 返回字段

```json
{
  "nodes": [],
  "edges": [],
  "evidence": []
}
```

| 字段 | 含义 | 前端用法 |
|---|---|---|
| `nodes` | 图谱节点列表，包括企业、产品、技术、基础设施等 | 用于画节点、分层展示、节点卡片 |
| `edges` | 图谱关系列表，包括供应、生产、支撑、应用等关系 | 用于画连线、展示上下游关系 |
| `evidence` | 证据列表，包括资料标题、来源、摘要等 | 用于节点详情或关系详情里的证据展示 |

### nodes 常见字段

| 字段 | 含义 |
|---|---|
| `id` | 节点唯一 ID |
| `name` | 节点名称 |
| `type` | 节点类型，例如 `Company`、`Product`、`Technology` |
| `layer` | 产业链层级，例如 `上游基础层`、`中游设施层` |
| `segment` | 细分环节，例如 `AI芯片/GPU`、`AI服务器` |
| `summary` | 节点简介 |
| `description` | 节点描述；当前后端会兼容 `summary` 和 `description` |
| `evidence_ids` | 节点关联的证据 ID 列表 |

### edges 常见字段

| 字段 | 含义 |
|---|---|
| `id` | 关系唯一 ID |
| `source` | 起点节点 ID，对应 `node.id` |
| `target` | 终点节点 ID，对应 `node.id` |
| `type` | 关系类型，例如 `PRODUCES`、`SUPPLIES_TO`、`SUPPORTS` |
| `name` | 中文关系名 |
| `summary` | 关系简介 |
| `description` | 关系描述；当前后端会兼容 `summary` 和 `description` |
| `confidence` | 可信度评分 |
| `evidence_ids` | 关系关联的证据 ID 列表 |

### evidence 常见字段

| 字段 | 含义 |
|---|---|
| `id` | 证据唯一 ID |
| `title` | 证据标题 |
| `source_type` | 来源类型 |
| `source_org` | 来源机构 |
| `summary` | 证据摘要 |
| `description` | 证据描述；当前后端会兼容 `summary`、`description` 和 `quote_or_summary` |
| `related_node_ids` | 关联节点 ID 列表 |
| `credibility_score` | 证据可信度评分 |

## 5. GET /api/node/{node_id}

### 用途

这是点击节点后的详情接口。前端在用户点击某个节点时，使用该节点的 `id` 请求详情数据。

注意：`node_id` 要使用 `node.id`，不要使用 `node.name`。例如使用 `segment_ai_server`，不要使用 `AI服务器`。

### 请求方式

```text
GET /api/node/{node_id}
```

### 示例请求

```bash
curl http://127.0.0.1:8000/api/node/segment_ai_server
```

### 示例返回结构

```json
{
  "node": {},
  "related_edges": [],
  "upstream_nodes": [],
  "downstream_nodes": [],
  "evidence": []
}
```

### 返回字段说明

| 字段 | 含义 | 前端用法 |
|---|---|---|
| `node` | 当前节点详情 | 详情面板主信息 |
| `related_edges` | 和当前节点相关的所有关系 | 展示相关关系、关系说明、证据 |
| `upstream_nodes` | 指向当前节点的上游节点 | 展示上游供应、依赖或支撑来源 |
| `downstream_nodes` | 当前节点指向的下游节点 | 展示下游服务对象、应用方向或被支撑对象 |
| `evidence` | 当前节点和相关关系对应的证据 | 展示资料来源、证据摘要和可信度 |

### 不存在的节点

如果 `node_id` 不存在，接口会返回 `404`：

```json
{
  "detail": "Node not found"
}
```

## 6. GET /api/search?q=关键词

### 用途

这是搜索接口。前端可以用它实现搜索框、快速定位节点、搜索相关证据等功能。

### 请求方式

```text
GET /api/search?q=关键词
```

### 示例请求

```bash
curl "http://127.0.0.1:8000/api/search?q=GPU"
```

### 搜索范围

当前搜索是简单关键词匹配，搜索范围包括：

- 节点名称：`node.name`
- 节点类型：`node.type`
- 产业层级：`node.layer`
- 细分环节：`node.segment`
- 节点描述：`node.summary` / `node.description`
- 关系名称：`edge.name`
- 关系类型：`edge.type`
- 关系描述：`edge.summary` / `edge.description`
- 证据标题：`evidence.title`
- 证据摘要：`evidence.summary`

如果搜索命中了某个节点，后端也会补充返回与该节点直接相关的关系和证据，方便前端展示上下文。

### 返回字段

```json
{
  "query": "GPU",
  "nodes": [],
  "edges": [],
  "evidence": []
}
```

| 字段 | 含义 |
|---|---|
| `query` | 原始搜索关键词 |
| `nodes` | 命中的节点列表 |
| `edges` | 命中的关系列表，或与命中节点相关的关系 |
| `evidence` | 命中的证据列表，或与命中节点、关系相关的证据 |

## 7. POST /api/ask

### 用途

这是第一周规则版问答接口，不调用真实大模型。它会从用户问题中提取关键词，再基于 nodes、edges、evidence 和 assessments 做简单匹配，最后返回一段结构化产业链分析回答。

当前 `/api/ask` 继续作为规则版兜底接口保留，不会被 `/api/agent` 替换。

### 请求方式

```text
POST /api/ask
```

### 请求示例

```json
{
  "question": "NVIDIA 在 AI 基建产业链中是什么位置？"
}
```

### curl 示例

```bash
curl -X POST http://127.0.0.1:8000/api/ask \
  -H "Content-Type: application/json" \
  -d '{"question":"NVIDIA 在 AI 基建产业链中是什么位置？"}'
```

### 返回字段

```json
{
  "question": "NVIDIA 在 AI 基建产业链中是什么位置？",
  "keywords": ["NVIDIA"],
  "answer": "基于当前 AI 基建产业链知识图谱，可以形成以下初步判断：...",
  "matched_nodes": [],
  "matched_edges": [],
  "evidence": []
}
```

| 字段 | 含义 |
|---|---|
| `question` | 用户原始问题 |
| `keywords` | 后端从问题中提取出的关键词 |
| `answer` | 规则版结构化回答 |
| `matched_nodes` | 问题匹配到的节点 |
| `matched_edges` | 问题匹配到的关系 |
| `evidence` | 问题匹配到的证据 |

### 当前限制

- 当前版本不调用真实 LLM。
- 当前回答来自关键词匹配和结构化图谱数据。
- 当前不支持复杂推理、多轮对话或实时外部数据。
- 第二周真实 Agent 问答请优先对接 `/api/agent`。

## 8. POST /api/agent

### 用途

这是第二周 Agent 问答接口。它不替换 `/api/ask`，而是在第一周规则问答基础上，按 `docs/Agent输出格式.md` 约定返回统一 JSON。

当前版本仍是规则/模拟版 Agent，暂时不调用真实 LLM。后续可以通过 `backend/services/llm_client.py` 接入真实大模型，并使用环境变量配置：

- `LLM_PROVIDER`
- `LLM_API_KEY`
- `LLM_MODEL`

代码中不会写入 API key。

### 请求方式

```text
POST /api/agent
```

### 请求示例

```json
{
  "question": "哪些环节属于高利润池？"
}
```

### curl 示例

```bash
curl -X POST http://127.0.0.1:8000/api/agent \
  -H "Content-Type: application/json" \
  -d '{"question":"哪些环节属于高利润池？"}'
```

### 问题类型识别

当前规则版 Agent 会做最小问题类型识别：

| 问题类型 | 触发示例 |
|---|---|
| 产业定位 | 位置、定位、属于、处于、哪个环节 |
| 上下游关系 | 上游、下游、上下游、关系、依赖、供应 |
| 证据查询 | 证据、依据、来源、支撑 |
| 利润池分析 | 利润池、高利润、赚钱、毛利、价值 |
| 控制点分析 | 控制点、卡点、壁垒、进入壁垒、关键资源 |
| 风险判断 | 风险、不确定性、约束 |

### 返回字段

```json
{
  "question": "哪些环节属于高利润池？",
  "answer_type": "profit_pool_analysis",
  "answer": "结构化回答文本",
  "industry_boundary": {},
  "entities": [],
  "relations": [],
  "evidence": [],
  "assessments": [],
  "profit_pool": [],
  "control_points": [],
  "risks": [],
  "limitations": "当前 /api/agent 是规则/模拟版 Agent，未接入真实大模型。"
}
```

| 字段 | 含义 |
|---|---|
| `question` | 用户原始问题 |
| `answer_type` | 问题类型，例如 `profit_pool_analysis`、`control_point_analysis`、`entity_positioning` |
| `answer` | 面向前端展示的主回答文本 |
| `industry_boundary` | 产业边界和层级定位，兼容当前 `layer` / `segment` / `entity_type` |
| `entities` | 回答涉及的节点 |
| `relations` | 回答涉及的关系 |
| `evidence` | 支撑回答的证据 |
| `assessments` | 回答涉及的分析判断 |
| `profit_pool` | 利润池、价值作用、市场空间相关判断 |
| `control_points` | 控制点强度、进入壁垒、关键资源相关判断 |
| `risks` | 风险水平相关判断 |
| `limitations` | 当前限制说明 |

### 当前限制

- 当前 `/api/agent` 仍是规则/模拟版 Agent。
- 当前不调用真实 LLM，不做多轮对话。
- 当前输出必须保持统一 JSON 格式，不允许返回不受控的纯文本。
- 后续接入真实大模型时，也应先检索 graph.json，再按统一格式组织输出。

## 9. 前端对接注意事项

1. 前端不要直接读取 `backend/data/graph.json`。
2. 前端统一通过 API 获取数据。
3. 节点唯一标识使用 `node.id`，不要使用 `node.name`。
4. `edge.source` 和 `edge.target` 对应 `node.id`。
5. 接口地址建议统一配置为 `API_BASE_URL`，例如 `http://127.0.0.1:8000`。
6. 前端要兼容空数组和缺失字段，例如 `nodes: []`、`evidence: []` 或某些节点缺少 `summary`。
7. 前端不要随意修改 `backend/` 文件。
8. 如果需要新增字段或接口，先和后端沟通，避免前后端字段不一致。

## 10. 常见测试命令

```bash
curl http://127.0.0.1:8000/api/health
```

```bash
curl http://127.0.0.1:8000/api/graph
```

```bash
curl http://127.0.0.1:8000/api/node/segment_ai_server
```

```bash
curl "http://127.0.0.1:8000/api/search?q=GPU"
```

```bash
curl -X POST http://127.0.0.1:8000/api/ask \
  -H "Content-Type: application/json" \
  -d '{"question":"NVIDIA 在 AI 基建产业链中是什么位置？"}'
```

```bash
curl -X POST http://127.0.0.1:8000/api/agent \
  -H "Content-Type: application/json" \
  -d '{"question":"哪些环节属于高利润池？"}'
```

## 11. 当前版本说明

- 当前版本用于第一周 Demo。
- 当前没有接入真实 LLM。
- 当前没有使用 LangChain、Neo4j、向量数据库。
- 当前主要用于图谱展示、节点详情、搜索、规则版问答和第二周 Agent 接口联调。
- `/api/ask` 是第一周规则版兜底问答。
- `/api/agent` 是第二周 Agent 问答接口，当前先用规则/模拟版实现，后续再接真实大模型。
