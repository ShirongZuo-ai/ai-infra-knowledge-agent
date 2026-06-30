# AI 基建产业链知识图谱 Schema 说明

本文档用于统一第一周知识图谱 Demo 的数据填写标准。当前 Demo 形态为框架图，因此 Schema 重点服务于：

- 页面按上游、中游、下游、支撑生态分类展示
- 搜索企业、产品、技术、政策等实体
- 点击实体后展示简介、详情、相关内容和证据
- 为后续 Agent 问答、风险分析、合作推荐保留结构化数据

## 一、数据文件说明

| 文件 | 作用 | 主要使用方 |
|---|---|---|
| `data/entities.csv` | 存放实体，也就是页面里可搜索、可点击、可展示的对象 | 前端、数据工程、Agent |
| `data/relations.csv` | 存放实体之间的结构化关系，不一定画成连线，但可用于详情页、推荐和问答 | 后端、Agent、前端详情页 |
| `data/evidence.csv` | 存放证据来源，用于支撑实体介绍和关系判断 | 资料负责人、数据工程、Agent |

## 二、entities.csv 字段定义

表头：

```csv
entity_id,name,entity_type,layer,segment,summary,evidence_ids
```

| 字段 | 是否必填 | 含义 | 填写示例 |
|---|---|---|---|
| `entity_id` | 必填 | 实体唯一 ID，全表不可重复 | `company_nvidia` |
| `name` | 必填 | 实体名称 | `NVIDIA` |
| `entity_type` | 必填 | 实体类型，只能从实体类型枚举中选择 | `Company` |
| `layer` | 必填 | 所属产业链层级 | `上游基础层` |
| `segment` | 必填 | 所属细分环节，由产业链结构负责人统一提供 | `AI芯片/GPU` |
| `summary` | 必填 | 一句话简介，用于搜索结果、卡片和详情页首屏展示 | `全球主要GPU和AI加速芯片企业` |
| `evidence_ids` | 必填 | 支撑该实体信息的证据 ID，多个值用英文分号分隔 | `ev_001;ev_002` |

说明：实体表只保留第一周 Demo 最需要的核心字段，所有字段均为必填。`summary` 用于框架图卡片、搜索结果和详情弹窗，不要求长，20-80 字即可。

## 三、实体类型定义

| entity_type | 中文名 | 定义 | 示例 |
|---|---|---|---|
| `Company` | 企业 | 产业链中的公司或机构主体 | `NVIDIA`、`浪潮信息`、`阿里云` |
| `Product` | 产品/服务 | 企业提供的硬件、软件、平台或服务 | `GPU`、`AI服务器`、`云算力服务` |
| `Technology` | 技术 | 支撑 AI 基建的关键技术、协议、架构或方案 | `HBM`、`液冷`、`InfiniBand` |
| `IndustrySegment` | 产业环节 | 产业链中的细分环节或模块 | `AI芯片/GPU`、`数据中心` |
| `Infrastructure` | 基础设施 | 数据中心、智算中心、算力集群等实体设施 | `智算中心`、`数据中心园区` |
| `Platform` | 平台 | 算力调度、大模型平台、云平台等平台型对象 | `阿里云百炼`、`火山方舟` |
| `Policy` | 政策 | 国家、地方、行业主管部门发布的政策文件或监管要求 | `算力基础设施政策` |
| `CapitalEvent` | 资本事件 | 融资、并购、战略投资、上市等事件 | `某芯片企业B轮融资` |
| `CustomerIndustry` | 客户行业 | AI 基建下游服务的行业客户 | `金融`、`制造`、`医疗` |
| `Region` | 区域 | 国家、城市群、产业集群、园区等空间对象 | `长三角`、`深圳` |
| `Risk` | 风险因素 | 影响产业链发展的风险或约束 | `供应链风险`、`能耗约束` |

## 四、relations.csv 字段定义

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
| `summary` | 必填 | 一句话说明这条关系为什么成立 | `NVIDIA提供GPU等AI加速芯片产品。` |
| `confidence` | 必填 | 可信度评分，1-5 分 | `5` |
| `evidence_ids` | 必填 | 支撑该关系的证据 ID，多个值用英文分号分隔 | `ev_001` |

说明：虽然当前前端不是节点连线图，但关系表仍然需要保留。它可以用于实体详情页中的“相关企业/相关产品/上下游关系”，也可以用于第二周 Agent 做问答、推荐和风险分析。

## 五、关系类型定义

| relation_type | 中文名 | 适用场景 | 示例 |
|---|---|---|---|
| `BELONGS_TO` | 属于 | 实体归属某个产业环节、层级或类别 | `NVIDIA` 属于 `AI芯片/GPU` |
| `PRODUCES` | 生产/提供 | 企业生产产品、提供平台或服务 | `NVIDIA` 生产/提供 `GPU` |
| `SUPPLIES_TO` | 供应给 | 上游实体向下游实体供应产品或服务 | `GPU厂商` 供应给 `AI服务器厂商` |
| `DEPENDS_ON` | 依赖 | 某产品、环节或企业依赖另一对象 | `AI服务器` 依赖 `GPU` |
| `APPLIES_TO` | 应用于 | 技术或产品应用于某场景、环节或设施 | `液冷技术` 应用于 `数据中心` |
| `SERVES` | 服务于 | 企业、平台或服务面向某类客户或行业 | `云算力服务` 服务于 `大模型企业` |
| `PARTNERS_WITH` | 合作 | 两个主体存在合作、联合方案或生态合作 | `云厂商` 合作 `服务器厂商` |
| `COMPETES_WITH` | 竞争 | 两个主体在产品、市场或技术路线上竞争 | `NVIDIA` 竞争 `AMD` |
| `INVESTS_IN` | 投资 | 企业、资本或机构投资另一主体 | `投资机构` 投资 `芯片企业` |
| `ACQUIRES` | 并购 | 一个主体收购或并购另一个主体 | `企业A` 并购 `企业B` |
| `LOCATED_IN` | 位于 | 基础设施、企业或项目位于某区域 | `智算中心` 位于 `某城市` |
| `AFFECTED_BY` | 受影响 | 某对象受政策、风险、能源等因素影响 | `数据中心` 受 `能耗政策` 影响 |
| `REPLACES` | 替代 | 一个产品、技术或企业可替代另一对象 | `国产GPU` 替代 `进口GPU` |
| `SUPPORTS` | 支撑 | 某对象为另一对象提供基础支撑 | `电力设备` 支撑 `数据中心运行` |

## 六、evidence.csv 字段定义

表头：

```csv
evidence_id,title,source_type,source_org,quote_or_summary,related_entity_ids,credibility_score
```

| 字段 | 是否必填 | 含义 | 填写示例 |
|---|---|---|---|
| `evidence_id` | 必填 | 证据唯一 ID，全表不可重复 | `ev_001` |
| `title` | 必填 | 资料标题 | `NVIDIA FY2025 Annual Report` |
| `source_type` | 必填 | 来源类型，只能从来源类型枚举中选择 | `年报` |
| `source_org` | 必填 | 来源机构、发布方或媒体名称 | `NVIDIA` |
| `quote_or_summary` | 必填 | 关键摘录或摘要，用于说明证据支持什么 | `年报披露其数据中心业务与GPU产品相关。` |
| `related_entity_ids` | 必填 | 关联实体 ID，多个值用英文分号分隔 | `company_nvidia;product_gpu` |
| `credibility_score` | 必填 | 证据可信度评分，1-5 分 | `5` |

说明：证据表只保留第一周验收和展示最需要的字段，所有字段均为必填。如果有链接、发布时间等补充信息，可以先写进 `quote_or_summary`，后续版本再扩展字段。

## 七、来源类型定义

| source_type | 说明 | 推荐可信度 |
|---|---|---|
| `官网` | 企业官网、产品页、官方博客 | 4-5 |
| `年报` | 企业年报、财报、10-K、公告文件 | 5 |
| `公告` | 交易所公告、公司公告、招股书 | 5 |
| `政策` | 政府、主管部门、地方政策文件 | 5 |
| `新闻` | 主流媒体、财经媒体、科技媒体报道 | 3-4 |
| `研报` | 券商、咨询机构、研究机构报告 | 3-4 |
| `数据库` | 产业数据库、企业数据库、统计数据库 | 3-4 |
| `课堂材料` | 课程资料、项目材料、老师提供资料 | 3-4 |

## 八、统一填写规则

### 1. ID 命名规则

| 类型 | 规则 | 示例 |
|---|---|---|
| 企业 | `company_英文或拼音简称` | `company_nvidia`、`company_inspur` |
| 产品/服务 | `product_英文或拼音简称` | `product_gpu`、`product_ai_server` |
| 技术 | `tech_英文或拼音简称` | `tech_hbm`、`tech_liquid_cooling` |
| 产业环节 | `segment_英文或拼音简称` | `segment_ai_chip` |
| 平台 | `platform_英文或拼音简称` | `platform_cloud_compute` |
| 政策 | `policy_编号或简称` | `policy_compute_001` |
| 风险 | `risk_英文或拼音简称` | `risk_energy_constraint` |
| 关系 | `rel_三位编号` | `rel_001` |
| 证据 | `ev_三位编号` | `ev_001` |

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

## 九、填写示例

### entities.csv 示例

```csv
entity_id,name,entity_type,layer,segment,summary,evidence_ids
company_nvidia,NVIDIA,Company,上游基础层,AI芯片/GPU,全球主要GPU和AI加速芯片企业,ev_001
```

### relations.csv 示例

```csv
relation_id,source_entity_id,target_entity_id,relation_type,relation_name_cn,summary,confidence,evidence_ids
rel_001,company_nvidia,product_gpu,PRODUCES,生产/提供,NVIDIA提供GPU等AI加速芯片产品。,5,ev_001
```

### evidence.csv 示例

```csv
evidence_id,title,source_type,source_org,quote_or_summary,related_entity_ids,credibility_score
ev_001,NVIDIA FY2025 Annual Report,年报,NVIDIA,年报披露其数据中心业务与GPU产品相关。,company_nvidia;product_gpu,5
```


## 十、给各负责人使用方式

| 负责人 | 需要使用的内容 |
|---|---|
| 企业与技术负责人 | 按 `entities.csv` 填企业、产品、技术实体 |
| 资料与证据负责人 | 按 `evidence.csv` 填来源、摘要、可信度 |
| 数据工程负责人 | 按三张表生成可被前端和后端读取的数据文件 |
| 前端与可视化负责人 | 使用 `layer`、`segment`、`summary` 做框架图、搜索结果和详情弹窗 |
| 后端与 Agent 负责人 | 使用 `relations.csv` 和 `evidence.csv` 做问答、推荐和证据追溯 |
