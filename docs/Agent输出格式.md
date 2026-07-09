# Agent 输出格式

本文档设计第二周 Agent 问答的统一输出格式。目标是让后端返回的数据既能支持产业链分析，也能被前端直接渲染。

## 1. 第二周统一输出 JSON

```json
{
  "question": "用户问题",
  "answer_type": "产业链定位 / 关系查询 / 证据查询 / 控制点分析 / 利润池分析 / 决策推理",
  "answer": "结构化回答文本",
  "industry_boundary": {
    "industry": "AI 基建",
    "layers": ["上游基础层", "中游设施层", "下游服务层", "支撑生态层"],
    "segments": ["AI芯片/GPU", "AI服务器", "数据中心", "云算力服务"],
    "entity_types": ["IndustrySegment", "Technology", "ProductService", "Company"]
  },
  "entities": [
    {
      "id": "segment_ai_server",
      "name": "AI服务器",
      "type": "IndustrySegment",
      "layer": "中游设施层",
      "segment": "AI服务器",
      "summary": "集成CPU、GPU、网络和存储的AI计算整机环节"
    }
  ],
  "relations": [
    {
      "id": "rel_101",
      "source": "segment_ai_chip",
      "target": "segment_ai_server",
      "type": "SUPPLIES_TO",
      "name": "供应给",
      "summary": "AI芯片和GPU为AI服务器提供核心计算加速能力",
      "confidence": 5,
      "evidence_ids": ["ev_001", "ev_006", "ev_036"]
    }
  ],
  "evidence": [
    {
      "id": "ev_036",
      "title": "AI服务器相关市场资料",
      "source_type": "研报",
      "source_org": "公开资料",
      "summary": "资料支持 AI服务器 环节的市场和产业链判断"
    }
  ],
  "profit_pool": [
    {
      "target_entity_id": "segment_ai_server",
      "value_level": "中",
      "score": 3,
      "summary": "AI服务器环节市场规模大但竞争激烈"
    }
  ],
  "control_points": [
    {
      "target_entity_id": "segment_ai_chip",
      "value_level": "高",
      "score": 5,
      "summary": "高端GPU、软件生态和供应链能力是关键控制点"
    }
  ],
  "limitations": "当前为第一周规则版问答，复杂分析将在第二周扩展"
}
```

## 2. 字段说明

| 字段 | 类型 | 含义 | 前端展示建议 |
|---|---|---|---|
| `question` | string | 用户原始问题 | 问答历史或问题标题 |
| `answer_type` | string | 回答类型 | 决定展示模块 |
| `answer` | string | 结构化回答文本 | 顶部总结卡片 |
| `industry_boundary` | object | 产业边界、层级和覆盖范围 | 产业链定位区 |
| `entities` | array | 回答涉及的实体节点 | 实体卡片或标签 |
| `relations` | array | 回答涉及的关系 | 关系列表或关系图 |
| `evidence` | array | 支撑回答的证据 | 证据列表 |
| `profit_pool` | array | 利润池相关判断 | 利润池模块 |
| `control_points` | array | 控制点、壁垒、关键资源相关判断 | 控制点模块 |
| `limitations` | string | 当前回答的局限说明 | 底部提示 |

## 3. answer_type 建议枚举

| answer_type | 说明 |
|---|---|
| `产业链定位` | 回答企业、技术、产品处于哪个层级或环节 |
| `关系查询` | 回答上下游、供应、依赖、支撑等关系 |
| `证据查询` | 回答某节点或关系有哪些证据支持 |
| `控制点分析` | 回答关键壁垒、稀缺资源、卡点 |
| `利润池分析` | 回答高利润环节、价值分布、商业吸引力 |
| `决策推理` | 回答进入某环节、合作对象、风险和机会等更复杂问题 |

实际接口中也可以使用英文枚举，例如 `entity_positioning`、`relation_query`、`evidence_query`、`control_point_analysis`、`profit_pool_analysis`。

## 4. 第一周 `/api/ask` 已经覆盖的字段

第一周规则版 `/api/ask` 已经可以返回：

| 字段 | 说明 |
|---|---|
| `question` | 用户原始问题 |
| `answer` | 规则版结构化回答文本 |
| `matched_nodes` | 匹配到的节点 |
| `matched_edges` | 匹配到的关系 |
| `evidence` | 匹配到的证据 |

这些字段已经可以支持第一周 Demo 中的问答摘要、相关节点展示和证据展示。

## 5. 第一周暂时缺少的字段

第一周 `/api/ask` 暂时还不完整覆盖以下第二周 Agent 字段：

| 字段 | 缺口说明 |
|---|---|
| `industry_boundary` | 尚未系统表达产业边界和四层结构 |
| `profit_pool` | 尚未完整抽取利润池判断 |
| `control_points` | 尚未完整抽取控制点、壁垒、关键资源 |

这些字段是第二周 Agent 升级重点。

## 6. 第二周升级方向

第二周目标是从规则版问答升级为 Agent 问答：

1. 基于 `backend/data/graph.json` 检索节点、关系和证据。
2. 基于 `data/assessments.csv` 或已同步到 graph.json 的 assessments 做结构化推理。
3. 根据问题类型组织 `industry_boundary`、`entities`、`relations`、`evidence`、`profit_pool`、`control_points`。
4. 输出必须是稳定 JSON，前端可以直接渲染，不依赖手工解析长文本。
5. 即使后续接入真实大模型，也必须保留结构化字段，避免只返回不可控自然语言。

## 7. 使用原则

- `id` 是实体和关系的唯一标识，前端不要用 `name` 当唯一标识。
- `relations.source` 和 `relations.target` 必须对应 `entities.id` 或图谱中的节点 ID。
- `evidence` 要能追溯到标题、来源类型、来源机构和摘要。
- `limitations` 必须保留，用来提示当前数据覆盖范围和分析局限。
