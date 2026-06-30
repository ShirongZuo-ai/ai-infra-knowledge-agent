# AI 基建产业链知识图谱 Schema 说明

本文档用于统一第一周知识图谱 Demo 的数据填写标准。当前项目选择 **AI 基建产业链** 作为样板产业，但 Schema 需要服务于后续泛化：同一套数据结构应能迁移到半导体、低空经济、新能源、医药等产业分析。

第一周知识图谱不仅要展示企业、产品、技术之间的关系，还要覆盖导师流程图第三部分：

- 产业链图：上游 / 中游 / 下游 / 支撑约束
- 价值链图：价值如何创造、交付、服务与复购
- 利润池：高 / 中 / 低 + 量化锚点
- 控制点：稀缺资源、标准、渠道、数据、牌照等

因此，本项目采用 **3 张事实表 + 1 张分析表**：

| 文件 | 作用 | 主要使用方 |
|---|---|---|
| `data/entities.csv` | 存放实体，也就是图谱里的对象或节点 | 前端、数据工程、Agent |
| `data/relations.csv` | 存放实体之间的事实关系 | 前端详情页、后端、Agent |
| `data/evidence.csv` | 存放证据来源，支撑实体、关系和分析判断 | 资料负责人、数据工程、Agent |
| `data/assessments.csv` | 存放分析判断，如利润池、进入壁垒、控制点强度 | 产品、产业研究、Agent |

## 一、entities.csv 字段定义

表头：

```csv
entity_id,name,entity_type,industry,layer,segment,summary,evidence_ids
```

| 字段 | 是否必填 | 含义 | 填写示例 |
|---|---|---|---|
| `entity_id` | 必填 | 实体唯一 ID，全表不可重复 | `company_nvidia` |
| `name` | 必填 | 实体名称 | `NVIDIA` |
| `entity_type` | 必填 | 实体类型，只能从实体类型枚举中选择 | `Company` |
| `industry` | 必填 | 所属产业，用于未来多产业复用 | `AI基建` |
| `layer` | 必填 | 所属产业链层级 | `上游基础层` |
| `segment` | 必填 | 所属细分环节，由产业链结构负责人统一提供 | `AI芯片/GPU` |
| `summary` | 必填 | 一句话简介，用于搜索结果、卡片和详情页展示 | `全球主要GPU和AI加速芯片企业` |
| `evidence_ids` | 必填 | 支撑该实体信息的证据 ID，多个值用英文分号分隔 | `ev_001;ev_002` |

说明：`entities.csv` 只记录事实对象，不直接承载复杂判断。利润高低、进入壁垒、风险水平等分析判断统一放入 `assessments.csv`。

## 二、实体类型定义

| entity_type | 中文名 | 定义 | AI 基建示例 |
|---|---|---|---|
| `Industry` | 产业 | 被分析的产业整体 | `AI基建` |
| `IndustrySegment` | 产业环节 | 上中下游中的细分环节 | `AI芯片/GPU`、`AI服务器`、`智算中心` |
| `Company` | 企业/机构 | 公司、研究机构、园区运营方等主体 | `NVIDIA`、`华为`、`阿里云` |
| `ProductService` | 产品/服务 | 硬件、软件、平台或服务 | `GPU`、`AI服务器`、`云算力服务` |
| `Technology` | 技术 | 技术路线、协议、架构、工艺或方案 | `HBM`、`液冷`、`InfiniBand` |
| `ApplicationScenario` | 应用场景 | 下游使用场景或客户场景 | `大模型训练`、`金融AI`、`工业AI` |
| `PolicyStandard` | 政策/标准 | 政策、监管要求、行业标准 | `东数西算`、`数据中心能效标准` |
| `Event` | 事件 | 发布、合作、投资、扩产、建设等动态 | `智算中心建设`、`新品发布` |
| `ControlPoint` | 控制点 | 稀缺资源、壁垒或关键卡点 | `高端GPU供给`、`电力指标`、`客户渠道` |
| `Region` | 区域 | 国家、城市、园区、产业集群 | `长三角`、`深圳`、`某智算园区` |

## 三、relations.csv 字段定义

表头：

```csv
relation_id,source_entity_id,target_entity_id,relation_type,relation_name_cn,summary,confidence,evidence_ids
```

| 字段 | 是否必填 | 含义 | 填写示例 |
|---|---|---|---|
| `relation_id` | 必填 | 关系唯一 ID，全表不可重复 | `rel_001` |
| `source_entity_id` | 必填 | 起点实体 ID，必须存在于 `entities.csv` | `company_nvidia` |
| `target_entity_id` | 必填 | 终点实体 ID，必须存在于 `entities.csv` | `product_gpu` |
| `relation_type` | 必填 | 关系类型，只能从关系类型枚举中选择 | `PRODUCES` |
| `relation_name_cn` | 必填 | 中文关系名 | `生产/提供` |
| `summary` | 必填 | 一句话说明这条关系为什么成立 | `NVIDIA 提供 GPU 等 AI 加速芯片产品。` |
| `confidence` | 必填 | 可信度评分，1-5 分 | `5` |
| `evidence_ids` | 必填 | 支撑该关系的证据 ID，多个值用英文分号分隔 | `ev_001` |

说明：第一周前端可以不把所有关系都画成点线图，但关系表必须保留。它用于详情页、搜索推荐、示例问答和第二周 Agent 推理。

## 四、关系类型定义

| relation_type | 中文名 | 用途 | 示例 |
|---|---|---|---|
| `BELONGS_TO` | 属于 | 实体属于某产业、层级或环节 | `GPU` 属于 `AI芯片/GPU` |
| `PRODUCES` | 生产/提供 | 企业提供产品、服务或平台 | `NVIDIA` 生产/提供 `GPU` |
| `SUPPLIES_TO` | 供应给 | 上游实体向下游实体供应产品或能力 | `GPU` 供应给 `AI服务器` |
| `DEPENDS_ON` | 依赖 | 某实体依赖另一实体 | `AI服务器` 依赖 `GPU` |
| `APPLIES_TO` | 应用于 | 技术或产品应用于场景、环节或设施 | `液冷` 应用于 `数据中心` |
| `SERVES` | 服务于 | 产品、平台或企业服务某类客户/场景 | `云算力服务` 服务于 `大模型训练` |
| `SUPPORTS` | 支撑 | 资源、技术、政策或设施支撑另一对象 | `电力设备` 支撑 `数据中心运行` |
| `AFFECTED_BY` | 受影响 | 某对象受政策、风险、事件等影响 | `数据中心` 受 `能耗政策` 影响 |
| `PARTNERS_WITH` | 合作 | 企业、平台、机构之间存在合作 | `云厂商` 合作 `服务器厂商` |
| `INVESTS_IN` | 投资 | 投资或资本关系 | `企业A` 投资 `企业B` |
| `COMPETES_WITH` | 竞争 | 企业、技术、产品之间存在竞争 | `国产GPU` 竞争 `进口GPU` |
| `CONTROLS` | 掌握控制点 | 企业、环节或技术掌握关键壁垒 | `NVIDIA` 掌握 `高端GPU生态` |
| `CONSTRAINS` | 约束 | 控制点、资源或风险约束某对象 | `电力指标` 约束 `智算中心` |
| `CREATES_VALUE_FOR` | 创造价值 | 表达价值链中的价值创造关系 | `AI芯片` 为 `AI服务器` 创造算力价值 |

## 五、evidence.csv 字段定义

表头：

```csv
evidence_id,title,source_type,source_org,publish_date,url_or_page,quote_or_summary,related_entity_ids,evidence_target,credibility_score
```

| 字段 | 是否必填 | 含义 | 填写示例 |
|---|---|---|---|
| `evidence_id` | 必填 | 证据唯一 ID，全表不可重复 | `ev_001` |
| `title` | 必填 | 资料标题 | `NVIDIA FY2025 Annual Report` |
| `source_type` | 必填 | 来源类型，只能从来源类型枚举中选择 | `年报` |
| `source_org` | 必填 | 来源机构、发布方或媒体名称 | `NVIDIA` |
| `publish_date` | 可选 | 发布时间，建议用 `YYYY-MM-DD` | `2025-02-26` |
| `url_or_page` | 可选 | 链接、页码或文件位置 | `https://...`、`第15页` |
| `quote_or_summary` | 必填 | 关键摘录或摘要，用于说明证据支持什么 | `年报披露其数据中心业务与GPU产品相关。` |
| `related_entity_ids` | 必填 | 关联实体 ID，多个值用英文分号分隔 | `company_nvidia;product_gpu` |
| `evidence_target` | 必填 | 证据支撑对象类型，只能从证据目标枚举中选择 | `企业关系` |
| `credibility_score` | 必填 | 证据可信度评分，1-5 分 | `5` |

## 六、来源类型定义

| source_type | 说明 | 推荐可信度 |
|---|---|---|
| `官网` | 企业官网、产品页、官方博客 | 4-5 |
| `年报` | 企业年报、财报、10-K、公告文件 | 5 |
| `公告` | 交易所公告、公司公告、招股书 | 5 |
| `政策` | 政府、主管部门、地方政策文件 | 5 |
| `标准` | 国家标准、行业标准、协会标准 | 4-5 |
| `新闻` | 主流媒体、财经媒体、科技媒体报道 | 3-4 |
| `研报` | 券商、咨询机构、研究机构报告 | 3-4 |
| `数据库` | 产业数据库、企业数据库、统计数据库 | 3-4 |
| `课堂材料` | 课程资料、项目材料、老师提供资料 | 3-4 |

## 七、证据目标定义

| evidence_target | 说明 |
|---|---|
| `产业链划分` | 支撑某环节是否属于上游、中游、下游或支撑生态 |
| `企业关系` | 支撑企业、产品、技术、客户之间的关系 |
| `技术判断` | 支撑关键技术、技术路线或技术壁垒判断 |
| `价值链判断` | 支撑价值创造、交付、服务关系判断 |
| `利润池判断` | 支撑利润水平、议价能力、商业价值判断 |
| `控制点判断` | 支撑稀缺资源、壁垒、卡点判断 |
| `风险判断` | 支撑风险、约束、不确定性判断 |
| `政策影响` | 支撑政策、标准、监管对产业的影响 |

## 八、assessments.csv 字段定义

表头：

```csv
assessment_id,target_entity_id,assessment_type,value_level,score,summary,basis,evidence_ids
```

| 字段 | 是否必填 | 含义 | 填写示例 |
|---|---|---|---|
| `assessment_id` | 必填 | 分析判断唯一 ID，全表不可重复 | `assess_001` |
| `target_entity_id` | 必填 | 被分析对象 ID，必须存在于 `entities.csv` | `segment_ai_chip` |
| `assessment_type` | 必填 | 分析类型，只能从分析类型枚举中选择 | `利润池` |
| `value_level` | 必填 | 高 / 中 / 低 / 待确认 | `高` |
| `score` | 必填 | 量化分数，1-5 分 | `5` |
| `summary` | 必填 | 简短判断 | `AI芯片环节技术壁垒高、议价能力强。` |
| `basis` | 必填 | 判断依据，说明为什么这样评估 | `高端GPU供给集中，训练算力需求强。` |
| `evidence_ids` | 必填 | 支撑证据 ID，多个值用英文分号分隔 | `ev_003;ev_004` |

说明：`assessments.csv` 主要承载非事实类判断。第一周可以优先对 `IndustrySegment` 做分析，不必每个企业都填满。

## 九、分析类型定义

| assessment_type | 说明 |
|---|---|
| `价值作用` | 该对象在价值链中创造、交付或承接什么价值 |
| `利润池` | 该对象对应的利润水平和商业价值 |
| `进入壁垒` | 进入该环节或掌握该能力的难度 |
| `控制点强度` | 该对象对产业链的控制能力或卡位能力 |
| `风险水平` | 该对象面临的风险或不确定性 |
| `合作价值` | 该对象作为合作方的价值 |
| `国产替代机会` | 国产替代或本土化机会 |
| `市场空间` | 市场规模、增长空间或需求强度 |

## 十、统一填写规则

### 1. ID 命名规则

| 类型 | 规则 | 示例 |
|---|---|---|
| 产业 | `industry_英文或拼音简称` | `industry_ai_infra` |
| 产业环节 | `segment_英文或拼音简称` | `segment_ai_chip` |
| 企业 | `company_英文或拼音简称` | `company_nvidia`、`company_inspur` |
| 产品/服务 | `product_英文或拼音简称` | `product_gpu`、`product_ai_server` |
| 技术 | `tech_英文或拼音简称` | `tech_hbm`、`tech_liquid_cooling` |
| 应用场景 | `scenario_英文或拼音简称` | `scenario_llm_training` |
| 政策/标准 | `policy_编号或简称` | `policy_compute_001` |
| 事件 | `event_编号或简称` | `event_datacenter_001` |
| 控制点 | `control_英文或拼音简称` | `control_high_end_gpu` |
| 区域 | `region_英文或拼音简称` | `region_yangtze_delta` |
| 关系 | `rel_三位编号` | `rel_001` |
| 证据 | `ev_三位编号` | `ev_001` |
| 分析判断 | `assess_三位编号` | `assess_001` |

### 2. 多值字段规则

同一个单元格内有多个值时，统一使用英文分号 `;` 分隔，不使用中文顿号、中文逗号或空格。

正确示例：

```text
GPU;CUDA;AI芯片
```

错误示例：

```text
GPU、CUDA、AI芯片
GPU，CUDA，AI芯片
```

### 3. 层级字段规则

`layer` 暂定只能填写以下四类：

| layer |
|---|
| `上游基础层` |
| `中游设施层` |
| `下游服务层` |
| `支撑生态层` |

`segment` 由产业链结构负责人统一提供。如果某个实体暂时无法归类，先标记为 `待确认`，后续统一清洗。

### 4. 可信度评分规则

| 分数 | 含义 |
|---|---|
| 5 | 官方来源或强证据，几乎可以直接采用 |
| 4 | 可靠媒体、权威研报或多个来源交叉验证 |
| 3 | 普通新闻、行业文章或单一非官方来源 |
| 2 | 信息不完整，需要进一步确认 |
| 1 | 仅作线索，不建议进入正式 Demo |

### 5. 分析评分规则

`assessments.csv` 中的 `score` 统一使用 1-5 分：

| 分数 | 含义 |
|---|---|
| 5 | 很高 / 很强 / 很值得关注 |
| 4 | 较高 / 较强 / 有明显价值 |
| 3 | 中等 / 需要结合场景判断 |
| 2 | 较低 / 短期价值有限 |
| 1 | 很低 / 暂不推荐 |

## 十一、填写示例

### entities.csv 示例

```csv
entity_id,name,entity_type,industry,layer,segment,summary,evidence_ids
company_nvidia,NVIDIA,Company,AI基建,上游基础层,AI芯片/GPU,全球主要GPU和AI加速芯片企业,ev_001
```

### relations.csv 示例

```csv
relation_id,source_entity_id,target_entity_id,relation_type,relation_name_cn,summary,confidence,evidence_ids
rel_001,company_nvidia,product_gpu,PRODUCES,生产/提供,NVIDIA 提供 GPU 等 AI 加速芯片产品。,5,ev_001
```

### evidence.csv 示例

```csv
evidence_id,title,source_type,source_org,publish_date,url_or_page,quote_or_summary,related_entity_ids,evidence_target,credibility_score
ev_001,NVIDIA FY2025 Annual Report,年报,NVIDIA,2025-02-26,https://www.nvidia.com/en-us/investor-relations/,年报披露其数据中心业务与 GPU 产品相关。,company_nvidia;product_gpu,企业关系,5
```

### assessments.csv 示例

```csv
assessment_id,target_entity_id,assessment_type,value_level,score,summary,basis,evidence_ids
assess_001,segment_ai_chip,利润池,高,5,AI芯片环节具有较高利润池和议价能力。,高端 GPU 供给集中且大模型训练需求强。,ev_001
```

## 十二、给各负责人使用方式

| 负责人 | 需要使用的内容 |
|---|---|
| 产品与 Schema 负责人 | 维护实体类型、关系类型、分析类型和验收规则 |
| 产业链结构负责人 | 按 `IndustrySegment` 和 `layer` 填产业链分层 |
| 企业与技术负责人 | 按 `Company`、`ProductService`、`Technology` 填企业、产品、技术 |
| 价值链与利润池负责人 | 使用 `CREATES_VALUE_FOR` 关系和 `assessments.csv` 填价值作用、利润池 |
| 控制点与风险负责人 | 使用 `ControlPoint`、`CONTROLS`、`CONSTRAINS` 和 `assessments.csv` 填控制点、壁垒、风险 |
| 资料与证据负责人 | 按 `evidence.csv` 填来源、摘要、可信度和支撑对象 |
| 数据工程负责人 | 按四张表生成可被前端和后端读取的数据文件 |
| 前端与可视化负责人 | 使用 `layer`、`segment`、`relation_type`、`assessment_type` 做框架图、搜索、详情和分析视图 |
| 后端与 Agent 负责人 | 使用 `relations.csv`、`evidence.csv`、`assessments.csv` 做问答、推荐和证据追溯 |
