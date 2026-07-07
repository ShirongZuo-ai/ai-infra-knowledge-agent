# AI 基建产业链知识图谱 Schema 说明

本文档用于统一 AI 基建产业链知识图谱的数据结构、实体颗粒度、关系定义、证据支撑和分析判断方式，支持第二周“可查询、可探索、可问答、可展示证据”的交互系统目标。

本版 Schema 重点围绕以下主链路组织：

产业层级  
-> 产业环节  
-> 关键技术  
-> 产品/服务  
-> 公司主体  
-> 主体关系  
-> 证据支撑  
-> 商业价值分析

项目继续采用 **3 张事实表 + 1 张分析表**：

| 文件 | 作用 | 主要使用方 |
|---|---|---|
| `data/entities.csv` | 存放实体，也就是图谱中的对象或节点 | 前端、数据工程、后端、Agent |
| `data/relations.csv` | 存放实体之间的事实关系 | 前端详情页、后端、Agent |
| `data/evidence.csv` | 存放证据来源，支撑实体、关系和分析判断 | 资料负责人、数据工程、Agent |
| `data/assessments.csv` | 存放分析判断，如利润池、控制点、风险、合作价值等 | 产品、产业研究、Agent |

---

## 一、整体数据逻辑

当前知识图谱分为五层逻辑：

### 1. 结构层

回答产业链如何分层、如何拆解环节。

对应对象：

- `layer`
- `segment`

### 2. 主体层

回答每个环节下有哪些主体。

对应对象：

- `IndustrySegment`
- `Technology`
- `ProductService`
- `Company`

### 3. 关系层

回答主体和主体之间如何连接。

对应对象：

- 层级归属关系
- 技术对应关系
- 产品对应关系
- 公司生产/提供关系
- 公司之间合作、竞争、供应关系

### 4. 证据层

回答实体、关系、分析判断的依据是什么。

对应对象：

- 官网
- 年报
- 公告
- 政策
- 新闻
- 研报
- 数据库
- 课堂材料

### 5. 分析层

回答主体的商业价值、利润池、控制点、风险和机会是什么。

对应对象：

- 产业环节分析
- 技术分析
- 产品/服务分析
- 公司分析

---

## 二、实体组织主链路

AI 基建产业链统一按以下主链路展开：

1. `layer`：产业层级  
   例如：上游基础层 / 中游设施层 / 下游服务层 / 支撑生态层

2. `segment`：产业环节  
   例如：AI芯片/GPU / AI服务器 / 数据中心 / 云算力服务

3. `technology`：关键技术  
   例如：HBM / InfiniBand / 液冷 / 虚拟化调度 / Chiplet

4. `product_service`：产品/服务  
   例如：训练GPU / 推理GPU / AI训练服务器 / GPU云主机 / 模型训练平台

5. `company`：公司主体  
   例如：NVIDIA / 华为 / 浪潮信息 / 阿里云 / 施耐德电气

图谱查询、关系检索、证据展示和问答输出，优先围绕这条主链路组织。

---

## 三、entities.csv 字段定义

### 1. 表头

```csv
entity_id,name,entity_type,industry,layer,segment,summary,evidence_ids
```

### 2. 字段说明

| 字段 | 是否必填 | 含义 | 填写示例 |
|---|---|---|---|
| `entity_id` | 必填 | 实体唯一 ID，全表不可重复 | `company_nvidia` |
| `name` | 必填 | 实体名称 | `NVIDIA` |
| `entity_type` | 必填 | 实体类型，只能从实体类型枚举中选择 | `Company` |
| `industry` | 必填 | 所属产业 | `AI基建` |
| `layer` | 必填 | 所属产业链层级 | `上游基础层` |
| `segment` | 必填 | 所属细分环节 | `AI芯片/GPU` |
| `summary` | 必填 | 一句话简介 | `全球主要GPU和AI加速芯片企业` |
| `evidence_ids` | 必填 | 支撑该实体信息的证据 ID，多个值用英文分号分隔 | `ev_001;ev_002` |

### 3. 表作用

`entities.csv` 用于存放图谱中的对象，是搜索、展示、问答、分析的基础锚点。

### 4. 完整实体类型定义

| entity_type | 中文名 | 定义 | 当前使用说明 |
|---|---|---|---|
| `Industry` | 产业 | 被分析的产业整体 | 当前产业统一为 AI基建，可保留但不是现阶段重点 |
| `IndustrySegment` | 产业环节 | 上中下游与支撑生态中的细分环节 | 当前分层结构的核心实体类型 |
| `Technology` | 技术 | 支撑某环节或产品能力形成的关键技术 | 当前重点补充对象之一 |
| `ProductService` | 产品/服务 | 面向市场或业务承载的产品、平台、方案、服务 | 当前重点补充对象之一 |
| `Company` | 公司主体 | 生产、提供、采购、销售、使用某产品/服务的企业或机构 | 当前重点补充对象之一 |
| `ApplicationScenario` | 应用场景 | 下游落地场景或业务场景 | 用于扩展场景问答和场景价值分析 |
| `PolicyStandard` | 政策/标准 | 政策文件、监管要求、行业标准 | 用于支撑政策影响与合规分析 |
| `ControlPoint` | 控制点 | 稀缺资源、核心卡点、壁垒点、关键约束点 | 用于控制点分析和竞争格局分析 |
| `Event` | 事件 | 投资、合作、扩产、建设、发布等动态事件 | 用于补充动态变化和阶段性影响 |
| `Region` | 区域 | 国家、城市、园区、产业集群等空间对象 | 用于区域布局和政策影响分析 |

### 5. 当前实体补充优先级

第一优先级：

- `IndustrySegment`
- `Technology`
- `ProductService`
- `Company`

第二优先级：

- `PolicyStandard`
- `ApplicationScenario`

第三优先级：

- `ControlPoint`
- `Event`
- `Region`

---

## 四、relations.csv 字段定义

### 1. 表头

```csv
relation_id,source_entity_id,target_entity_id,relation_type,relation_name_cn,summary,confidence,evidence_ids
```

### 2. 字段说明

| 字段 | 是否必填 | 含义 | 填写示例 |
|---|---|---|---|
| `relation_id` | 必填 | 关系唯一 ID，全表不可重复 | `rel_001` |
| `source_entity_id` | 必填 | 起点实体 ID，必须存在于 `entities.csv` | `company_nvidia` |
| `target_entity_id` | 必填 | 终点实体 ID，必须存在于 `entities.csv` | `product_training_gpu` |
| `relation_type` | 必填 | 关系类型，只能从关系类型枚举中选择 | `PRODUCES` |
| `relation_name_cn` | 必填 | 中文关系名 | `生产/提供` |
| `summary` | 必填 | 一句话说明这条关系为什么成立 | `NVIDIA 提供训练GPU产品。` |
| `confidence` | 必填 | 关系可信度，1-5 分 | `5` |
| `evidence_ids` | 必填 | 支撑该关系的证据 ID，多个值用英文分号分隔 | `ev_010` |

### 3. 表作用

`relations.csv` 用于表达层级之间和主体之间的连接关系。典型关系统一进入关系表，不在产业拆解文档中展开固化。

### 4. 关系类型定义

#### 4.1 结构关系

| relation_type | 中文名 | 说明 | 示例 |
|---|---|---|---|
| `BELONGS_TO` | 属于 | 实体属于某产业环节或类别 | `HBM` 属于 `存储与内存` |
| `USES_TECHNOLOGY` | 采用技术 | 产品/服务采用某种技术 | `训练GPU` 采用 `HBM` |
| `CORRESPONDS_TO_PRODUCT` | 对应产品/服务 | 技术对应的产品/服务对象 | `液冷` 对应 `液冷机柜` |

#### 4.2 业务关系

| relation_type | 中文名 | 说明 | 示例 |
|---|---|---|---|
| `PRODUCES` | 生产/提供 | 公司生产或提供某产品/服务 | `NVIDIA` 生产 `训练GPU` |
| `SUPPLIES_TO` | 供应给 | 上游向下游供应产品或能力 | `训练GPU` 供应给 `AI训练服务器` |
| `DEPENDS_ON` | 依赖 | 某主体依赖另一主体 | `AI训练服务器` 依赖 `训练GPU` |
| `SERVES` | 服务于 | 产品、平台或企业服务某类客户或场景 | `GPU云主机` 服务于 `大模型训练` |
| `SUPPORTS` | 支撑 | 技术、设备、政策、设施支撑另一对象 | `液冷` 支撑 `数据中心` |
| `PARTNERS_WITH` | 合作 | 企业之间存在合作关系 | `神州数码` 合作 `华为` |
| `COMPETES_WITH` | 竞争 | 企业、产品、技术之间存在竞争 | `NVIDIA` 竞争 `AMD` |
| `AFFECTED_BY` | 受影响 | 某主体受政策、风险、事件影响 | `数据中心` 受 `能耗政策` 影响 |
| `CONSTRAINS` | 约束 | 某资源或因素约束另一主体 | `电力指标` 约束 `智算中心` |

### 5. confidence 评分规则

`confidence` 由两部分共同决定：

- 证据权威性
- 关系表述的直接程度

| 分数 | 含义 |
|---|---|
| `5` | 官方来源直接明确支撑，或多个权威来源一致支撑 |
| `4` | 权威来源较强支撑，关系基本明确，但有少量归纳 |
| `3` | 普通来源或二级资料支撑，关系成立但带推断 |
| `2` | 暂时性判断，证据不足，需要补证 |
| `1` | 仅作线索，不建议进入正式版本 |

---

## 五、evidence.csv 字段定义

### 1. 表头

```csv
evidence_id,title,source_type,source_org,publish_date,url,quote_or_summary,related_entity_ids,evidence_target,credibility_score
```

### 2. 字段说明

| 字段 | 是否必填 | 含义 | 填写示例 |
|---|---|---|---|
| `evidence_id` | 必填 | 证据唯一 ID，全表不可重复 | `ev_001` |
| `title` | 必填 | 资料标题 | `NVIDIA Annual Report` |
| `source_type` | 必填 | 来源类型，只能从来源类型枚举中选择 | `年报` |
| `source_org` | 必填 | 来源机构、发布方或媒体名称 | `NVIDIA` |
| `publish_date` | 必填 | 发布日期，建议用 `YYYY-MM-DD`，没有则写 `待确认` | `2025-02-26` |
| `url` | 必填 | 链接 | `https://...` |
| `quote_or_summary` | 必填 | 关键摘录或摘要，用于说明证据支持什么 | `年报披露其数据中心业务与GPU产品相关。` |
| `related_entity_ids` | 必填 | 关联实体 ID，多个值用英文分号分隔 | `company_nvidia;product_training_gpu` |
| `evidence_target` | 必填 | 证据支撑对象类型 | `企业关系` |
| `credibility_score` | 必填 | 证据可信度，1-5 分 | `5` |

### 3. 表作用

`evidence.csv` 用于支撑三类内容：

1. 层级和环节划分是否合理
2. 关系是否成立
3. 分析判断是否有依据

### 4. 证据支撑对象类型

| evidence_target | 说明 |
|---|---|
| `产业链划分` | 支撑层级、环节、分层结构 |
| `技术判断` | 支撑技术路线、技术壁垒判断 |
| `企业关系` | 支撑企业、产品、客户、合作、供应等关系 |
| `价值链判断` | 支撑价值创造、交付、服务关系判断 |
| `利润池判断` | 支撑利润水平、议价能力、商业价值判断 |
| `控制点判断` | 支撑稀缺资源、壁垒、卡点判断 |
| `风险判断` | 支撑风险和约束判断 |
| `政策影响` | 支撑政策、标准、监管影响 |

### 5. 来源类型定义

| source_type | 说明 | 推荐可信度 |
|---|---|---|
| `官网` | 企业官网、产品页、官方博客 | 4-5 |
| `年报` | 企业年报、财报、10-K、公告文件 | 5 |
| `公告` | 公司公告、交易所公告、招股书 | 5 |
| `政策` | 政府、主管部门、地方政策文件 | 5 |
| `标准` | 国家标准、行业标准、协会标准 | 4-5 |
| `新闻` | 主流媒体、财经媒体、科技媒体报道 | 3-4 |
| `研报` | 券商、咨询机构、研究机构报告 | 3-4 |
| `数据库` | 产业数据库、企业数据库、统计数据库 | 3-4 |
| `课堂材料` | 课程资料、项目材料、老师提供资料 | 3-4 |

### 6. credibility_score 评分规则

| 分数 | 含义 |
|---|---|
| `5` | 官网、年报、公告、政策原文等强证据 |
| `4` | 权威媒体、头部机构报告、交叉验证资料 |
| `3` | 一般新闻、行业综述、二级资料 |
| `2` | 可信度较弱，需要进一步确认 |
| `1` | 仅作线索，不建议正式使用 |

---

## 六、assessments.csv 字段定义

### 1. 表头

```csv
assessment_id,target_entity_id,assessment_type,value_level,score,summary,basis,evidence_ids
```

### 2. 字段说明

| 字段 | 是否必填 | 含义 | 填写示例 |
|---|---|---|---|
| `assessment_id` | 必填 | 分析判断唯一 ID，全表不可重复 | `assess_001` |
| `target_entity_id` | 必填 | 被分析对象 ID，必须存在于 `entities.csv` | `segment_ai_chip` |
| `assessment_type` | 必填 | 分析类型，只能从分析类型枚举中选择 | `利润池` |
| `value_level` | 必填 | 结论层级，高 / 中 / 低 / 待确认 | `高` |
| `score` | 必填 | 量化评分，1-5 分 | `5` |
| `summary` | 必填 | 一句话结论 | `AI芯片环节利润池高、议价能力强。` |
| `basis` | 必填 | 判断依据 | `高端GPU供给集中，需求强，壁垒高。` |
| `evidence_ids` | 必填 | 支撑证据 ID，多个值用英文分号分隔 | `ev_021;ev_022` |

### 3. 表作用

`assessments.csv` 用于存放对实体的商业分析判断，而不是客观事实本身。

### 4. 分析对象范围

`target_entity_id` 可指向以下实体类型：

- `IndustrySegment`
- `Technology`
- `ProductService`
- `Company`
- 之后可扩展到 `ControlPoint`、`ApplicationScenario`

### 5. 分析覆盖原则

#### 5.1 基础覆盖

对所有 `IndustrySegment` 做基础分析，至少覆盖：

- `价值作用`
- `利润池`
- `控制点强度`
- `风险水平`

#### 5.2 深度覆盖

对关键 `Technology`、`ProductService`、`Company` 做深分析，补充：

- `合作价值`
- `市场空间`
- `进入壁垒`
- `国产替代机会`

### 6. 分析类型定义

| assessment_type | 说明 |
|---|---|
| `价值作用` | 该主体在价值链中创造或承接什么价值 |
| `利润池` | 该主体的利润水平和商业价值 |
| `进入壁垒` | 进入该主体所在领域的难度 |
| `控制点强度` | 该主体的控制力、卡位能力、稀缺性 |
| `风险水平` | 该主体面临的风险或约束 |
| `合作价值` | 该主体作为合作对象的价值 |
| `国产替代机会` | 是否具备国产替代或本土替代机会 |
| `市场空间` | 是否具备较大市场规模或增长空间 |

### 7. score 评分规则

| 分数 | 含义 |
|---|---|
| `5` | 很高 / 很强 / 非常值得关注 |
| `4` | 较高 / 较强 / 有明显价值 |
| `3` | 中等 / 需要结合场景判断 |
| `2` | 较低 / 短期价值有限 |
| `1` | 很低 / 暂不推荐 |

---

## 七、层级字段规则

### 1. layer 统一枚举值

| layer |
|---|
| `上游基础层` |
| `中游设施层` |
| `下游服务层` |
| `支撑生态层` |

### 2. segment 填写原则

`segment` 由产业链结构负责人统一定义。当前所有技术、产品/服务、公司主体，原则上都优先挂接到已定义的细分环节下。

---

## 八、ID 命名规则

| 类型 | 规则 | 示例 |
|---|---|---|
| 产业环节 | `segment_英文或拼音简称` | `segment_ai_chip` |
| 技术 | `tech_英文或拼音简称` | `tech_hbm` |
| 产品/服务 | `product_英文或拼音简称` | `product_training_gpu` |
| 公司 | `company_英文或拼音简称` | `company_nvidia` |
| 应用场景 | `scenario_英文或拼音简称` | `scenario_llm_training` |
| 政策/标准 | `policy_编号或简称` | `policy_compute_001` |
| 控制点 | `control_英文或拼音简称` | `control_high_end_gpu_supply` |
| 事件 | `event_编号或简称` | `event_datacenter_build_001` |
| 区域 | `region_英文或拼音简称` | `region_yangtze_delta` |
| 关系 | `rel_三位编号` | `rel_001` |
| 证据 | `ev_三位编号` | `ev_001` |
| 分析判断 | `assess_三位编号` | `assess_001` |

---

## 九、多值字段规则

同一个单元格内有多个值时，统一使用英文分号 `;` 分隔。

正确示例：

```text
ev_001;ev_002
```

错误示例：

```text
ev_001、ev_002
ev_001，ev_002
```

---

## 十、当前推荐的数据建设顺序

1. 先确定四层结构和细分环节
2. 再补 `Technology`
3. 再补 `ProductService`
4. 再补 `Company`
5. 再补 `relations.csv`
6. 再补 `evidence.csv`
7. 最后补 `assessments.csv`

实际工作中允许迭代推进：

- 先形成实体和关系骨架
- 再补证据
- 回填 `evidence_ids`
- 最后补商业分析

---

## 十一、当前版本重点结论

当前 Schema 已细化为：

结构层  
-> 环节层  
-> 技术层  
-> 产品/服务层  
-> 公司主体层  
-> 关系层  
-> 证据层  
-> 分析层

其中：

- `IndustrySegment` 承载产业链框架
- `Technology` 承载能力来源
- `ProductService` 承载业务颗粒度
- `Company` 承载主体关系和可查询对象
- `relations.csv` 承载层级关系和业务关系
- `evidence.csv` 承载依据
- `assessments.csv` 承载商业价值分析
