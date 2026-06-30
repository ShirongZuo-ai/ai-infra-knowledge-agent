# Agent 输出格式设计

本文档用于设计产业链分析 Agent 的统一输出格式。当前第一周 `/api/ask` 仍是规则版问答，本文档主要为第二周真实 Agent 升级和第三周决策分析场景提前约定数据结构。

## 1. 设计目的

需要统一 Agent 输出格式，主要原因如下：

- 方便前端展示：前端可以稳定地把回答拆成主回答、相关实体、关系链、证据、利润池和控制点等模块。
- 方便后端接口稳定：后端可以在不频繁改接口字段的情况下，逐步增强 Agent 能力。
- 方便第二周升级真实 Agent：第二周接入更完整的产业链分析逻辑时，可以沿用同一套返回结构。
- 方便第三周接入决策分析：企业进入、合作推荐、风险判断等场景可以复用实体、关系、证据、控制点和利润池字段。

## 2. 输出格式总览

建议第二周开始逐步向以下 JSON 格式靠拢：

```json
{
  "question": "用户问题",
  "answer_type": "产业链定位 / 关系查询 / 证据查询 / 控制点分析 / 利润池分析 / 进入分析",
  "answer": "结构化回答文本",
  "industry_boundary": {
    "industry": "AI 基建",
    "layers": ["上游基础层", "中游设施层", "下游服务层", "支撑生态层"],
    "segments": []
  },
  "entities": [],
  "relations": [],
  "evidence": [],
  "profit_pool": [],
  "control_points": [],
  "limitations": "当前为第一周规则版问答，复杂分析将在第二周扩展"
}
```

这个格式的核心思想是：`answer` 用来给用户读，其他字段用来给前端展示和后端继续分析。

## 3. 字段说明

| 字段 | 类型 | 说明 |
|---|---|---|
| `question` | string | 用户原始问题，方便前端展示和后端调试 |
| `answer_type` | string | 问题类型，例如产业链定位、关系查询、证据查询、控制点分析、利润池分析、进入分析 |
| `answer` | string | 面向用户的结构化回答文本，是前端展示的主回答 |
| `industry_boundary` | object | 产业边界信息，用于说明当前回答限定在哪个产业、哪些层级和哪些细分环节内 |
| `entities` | array | 回答涉及的实体节点，例如企业、产品、技术、产业环节、基础设施 |
| `relations` | array | 回答涉及的关系，例如供应、依赖、支撑、应用、合作、竞争 |
| `evidence` | array | 支撑回答的证据来源，包括标题、来源、摘要、可信度等 |
| `profit_pool` | array | 利润池或价值判断结果，可来自 `assessments.csv` 或后续 Agent 分析 |
| `control_points` | array | 控制点、卡点、壁垒或关键资源判断，可来自图谱关系和分析表 |
| `limitations` | string | 当前回答限制说明，例如数据不足、第一周规则版、不包含实时信息等 |

### industry_boundary

`industry_boundary` 用于表达回答的产业范围，避免 Agent 回答过散。建议结构：

```json
{
  "industry": "AI 基建",
  "layers": ["上游基础层", "中游设施层", "下游服务层", "支撑生态层"],
  "segments": ["AI芯片/GPU", "AI服务器", "数据中心"]
}
```

### entities

`entities` 建议复用图谱中的节点结构：

```json
{
  "id": "company_nvidia",
  "name": "NVIDIA",
  "type": "Company",
  "layer": "上游基础层",
  "segment": "AI芯片/GPU",
  "summary": "全球主要 GPU 和 AI 加速芯片企业",
  "evidence_ids": ["ev_001"]
}
```

### relations

`relations` 建议复用图谱中的边结构：

```json
{
  "id": "rel_001",
  "source": "company_nvidia",
  "target": "product_gpu",
  "type": "PRODUCES",
  "name": "生产/提供",
  "summary": "NVIDIA 提供 GPU 等 AI 加速芯片产品。",
  "evidence_ids": ["ev_001"]
}
```

### evidence

`evidence` 用于支撑回答，建议至少包含：

```json
{
  "id": "ev_001",
  "title": "NVIDIA 数据中心业务与 GPU 产品资料",
  "source_type": "官网/年报",
  "source_org": "NVIDIA",
  "summary": "公开资料显示，NVIDIA 数据中心业务与 GPU、AI 加速计算产品密切相关。",
  "credibility_score": 5
}
```

### profit_pool

`profit_pool` 用于表达利润池或价值判断，第二周以后可以从 `assessments.csv` 生成：

```json
{
  "target_entity_id": "segment_ai_chip",
  "value_level": "高",
  "score": 5,
  "summary": "AI芯片环节技术壁垒高、议价能力强。",
  "basis": "高端GPU供给集中，训练算力需求强。",
  "evidence_ids": ["ev_003"]
}
```

### control_points

`control_points` 用于表达关键控制点、壁垒或资源约束：

```json
{
  "target_entity_id": "control_high_end_gpu",
  "name": "高端GPU供给",
  "control_type": "稀缺资源",
  "strength": "高",
  "summary": "高端 GPU 供给会影响 AI 服务器和智算中心建设节奏。",
  "evidence_ids": ["ev_001"]
}
```

## 4. 第一周实际返回格式

当前第一周 `/api/ask` 已经返回：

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

当前已经覆盖：

- 实体：通过 `matched_nodes` 返回。
- 关系：通过 `matched_edges` 返回。
- 证据：通过 `evidence` 返回。

当前暂未覆盖：

- 利润池；
- 控制点；
- 进入壁垒；
- 合作推荐；
- 风险判断；
- 复杂决策分析。

第一周为了保持 Demo 简单稳定，暂时不需要强行改成完整 Agent 输出格式。后续可以在兼容当前字段的基础上逐步增加新字段。

## 5. 第二周升级方向

第二周可以在 `/api/ask` 返回中新增：

- `industry_boundary`：说明问题涉及的产业边界、层级和环节。
- `profit_pool`：返回利润池、价值水平、商业吸引力判断。
- `control_points`：返回关键控制点、壁垒、稀缺资源或约束条件。
- `reasoning_steps`：返回简短推理步骤，方便调试和展示。
- `evidence_chain`：把回答中的判断和证据 ID 对应起来。

结合 `assessments.csv`，第二周可以支持：

- 利润池分析；
- 进入壁垒分析；
- 控制点判断；
- 风险分析；
- 合作价值分析；
- 国产替代机会分析。

建议第二周不要一开始追求复杂多轮对话，而是先把“问题类型识别 + 图谱检索 + 证据引用 + 分析表补充”这条链路跑通。

## 6. 第三周决策场景输出格式

第三周进入企业进入、合作推荐、风险判断等决策场景后，可以设计更复杂的输出结构。

示例：

```json
{
  "decision_scenario": "进入 AI 服务器环节",
  "recommended_path": "优先从服务器集成、渠道合作或特定行业场景切入，避免直接进入高端 GPU 供给等强控制点环节。",
  "key_opportunities": [
    {
      "name": "行业客户定制化需求",
      "summary": "金融、制造、医疗等行业对专用 AI 算力方案存在差异化需求。"
    }
  ],
  "key_risks": [
    {
      "name": "上游 GPU 供给约束",
      "summary": "AI 服务器高度依赖 GPU 等核心加速部件，上游供给波动会影响交付能力。"
    }
  ],
  "control_points": [
    {
      "name": "高端 GPU 供给",
      "strength": "高",
      "summary": "高端 GPU 是 AI 服务器的重要控制点。"
    }
  ],
  "required_resources": [
    {
      "name": "服务器集成能力",
      "summary": "需要具备硬件集成、散热、电源和整机调优能力。"
    }
  ],
  "evidence": []
}
```

### 决策场景字段说明

| 字段 | 说明 |
|---|---|
| `decision_scenario` | 当前决策问题或分析场景 |
| `recommended_path` | 建议路径或总体判断 |
| `key_opportunities` | 主要机会点 |
| `key_risks` | 主要风险点 |
| `control_points` | 关键控制点或进入壁垒 |
| `required_resources` | 进入该环节需要的资源、能力或合作条件 |
| `evidence` | 支撑判断的证据 |

这个格式不建议第一周使用，第三周再根据真实场景逐步完善。

## 7. 前端展示建议

前端可以按模块展示 Agent 返回内容：

- `answer` 显示为主回答，放在问答区域最上方。
- `entities` 显示为相关节点卡片，可以点击后打开节点详情。
- `relations` 显示为关系链，例如“企业 -> 产品 -> 设施”。
- `evidence` 显示为证据卡片，包括标题、来源、摘要和可信度。
- `profit_pool` 显示为价值判断，例如高 / 中 / 低、评分和依据。
- `control_points` 显示为关键控制点，例如稀缺资源、技术壁垒、渠道或政策约束。
- `limitations` 显示为提示信息，告诉用户当前回答的限制和后续增强方向。

第一周前端可以只展示 `answer`、`matched_nodes`、`matched_edges` 和 `evidence`。第二周再逐步增加利润池、控制点和推理过程模块。

## 8. 当前版本说明

第一周只需要规则版输出。

当前版本：

- 不接入真实 LLM；
- 不做复杂推理；
- 不使用 LangChain、Neo4j 或向量数据库；
- 主要基于图谱中的实体、关系和证据做关键词匹配；
- 输出重点是支持 Demo 展示和前后端联调。

第二周再基于正式图谱数据和 `assessments.csv` 升级，逐步支持产业边界、利润池、控制点、进入壁垒、风险判断和证据链。
