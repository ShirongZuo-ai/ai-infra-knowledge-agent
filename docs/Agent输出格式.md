# Agent 输出格式

本文档定义第二周产业链 Agent 的统一 JSON 输出格式。第一周 `/api/ask` 主要返回实体、关系和证据；第二周加入 `assessments`、`profit_pool`、`control_points`、`risks`；第三周再扩展决策建议、风险判断和投入产出分析。

## 1. 统一 JSON 示例

```json
{
  "question": "如果一家企业想进入 AI 服务器环节，需要关注哪些控制点和上游资源？",
  "answer_type": "control_point_analysis",
  "answer": "AI 服务器位于中游设施层，核心上游资源包括 AI芯片/GPU、CPU/DPU/NPU、存储与内存、网络与光模块。进入该环节需要重点关注高端芯片供给、软硬件适配、客户渠道和运维交付能力。目前回答来自规则检索和结构化图谱，后续可接入真实大模型做综合分析。",
  "industry_boundary": {
    "industry": "AI基建",
    "layer": "中游设施层",
    "segment": "AI服务器",
    "entity_type": "IndustrySegment",
    "industry_chain": "AI基建产业链",
    "industry_segment": "AI服务器",
    "technology": ["GPU", "CPU/DPU/NPU", "HBM", "高速网络"],
    "product_service": ["AI服务器"],
    "company": ["浪潮信息"]
  },
  "entities": [
    {
      "id": "segment_ai_server",
      "name": "AI服务器",
      "type": "IndustrySegment",
      "layer": "中游设施层",
      "segment": "AI服务器",
      "summary": "集成CPU GPU网络和存储的AI计算整机环节"
    },
    {
      "id": "company_inspur",
      "name": "浪潮信息",
      "type": "Company",
      "layer": "中游设施层",
      "segment": "AI服务器",
      "summary": "AI服务器和算力基础设施供应商"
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
  "assessments": [
    {
      "id": "assess_008",
      "target_entity_id": "segment_ai_server",
      "type": "利润池",
      "value_level": "中",
      "score": 3,
      "summary": "市场规模巨大但竞争激烈，头部厂商通过规模效应保持利润",
      "basis": "服务器市场规模较大，但整机环节竞争强，利润水平低于高端芯片环节。",
      "evidence_ids": ["ev_036", "ev_037", "ev_038"]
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
      "summary": "高端GPU、软件生态和供应链能力是关键控制点"
    }
  ],
  "risks": [
    {
      "target_entity_id": "segment_intelligent_compute_center",
      "value_level": "中",
      "summary": "大规模基建面临能耗指标和投资回报周期的双重风险"
    }
  ],
  "limitations": "当前输出来自结构化图谱和规则检索，未接入真实大模型，不能替代完整投研或商业尽调。"
}
```

## 2. 字段解释

| 字段 | 类型 | 含义 |
|---|---|---|
| `question` | string | 用户原始问题 |
| `answer_type` | string | 回答类型，例如 `entity_positioning`、`relation_query`、`profit_pool_analysis`、`control_point_analysis`、`risk_analysis` |
| `answer` | string | 面向用户展示的主回答 |
| `industry_boundary` | object | 产业边界和层级定位，兼容当前四层结构并预留未来五级表达 |
| `entities` | array | 回答涉及的节点，使用 `id` 作为唯一标识 |
| `relations` | array | 回答涉及的关系，使用 `source` / `target` 指向节点 ID |
| `evidence` | array | 支撑回答的证据来源 |
| `assessments` | array | 原始分析判断，包括利润池、控制点强度、进入壁垒、风险水平等 |
| `profit_pool` | array | 从 assessments 中抽取的利润池、价值作用、市场空间相关判断 |
| `control_points` | array | 从 assessments 中抽取的控制点强度、进入壁垒、关键资源相关判断 |
| `risks` | array | 从 assessments 中抽取的风险水平相关判断 |
| `limitations` | string | 数据不足、规则版问答、未接入真实大模型等限制说明 |

## 3. industry_boundary 兼容规则

当前四层结构继续保留：

| 字段 | 说明 |
|---|---|
| `layer` | 当前产业链层级，例如上游基础层、中游设施层、下游服务层、支撑生态层 |
| `segment` | 当前细分环节，例如 AI芯片/GPU、AI服务器、数据中心 |
| `entity_type` | 当前实体类型，例如 IndustrySegment、Company、ProductService、Technology |

未来五级表达预留：

| 字段 | 说明 |
|---|---|
| `industry_chain` | 产业链整体，例如 AI基建产业链 |
| `industry_segment` | 产业环节，例如 AI服务器 |
| `technology` | 涉及技术，例如 GPU、HBM、液冷 |
| `product_service` | 涉及产品或服务，例如 AI服务器、云算力服务 |
| `company` | 涉及企业，例如浪潮信息、华为云 |

## 4. 阶段说明

第一周 `/api/ask` 主要返回实体、关系、证据，并保留旧字段兼容前端。

第二周加入 `assessments`、`profit_pool`、`control_points`、`risks`，让 Agent 能回答利润池、控制点、进入壁垒和风险类问题。

第三周加入更完整的决策建议、风险判断、投入产出分析、合作对象推荐和企业进入策略。
