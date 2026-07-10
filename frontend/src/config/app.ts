export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '';

export const LAYER_ORDER = ['上游基础层', '中游设施层', '下游服务层', '支撑生态层'];

// ============ 产业大类(层与环节之间的分组) ============
// 命名对齐前瞻产业研究院 AI 算力产业链全景图谱与信通院「算力生产-聚合-调度-释放」框架。
// 注意:这本质是数据,临时放前端配置;后续应由数据组挪入 entities.csv(加 category 列)。
// 支撑生态层数据尚薄(多环节 0~1 实体),暂不分大类,保持平铺。
export const SEGMENT_CATEGORY_MAP: Record<string, string> = {
  // 上游基础层
  GPU: '算力芯片',
  AI芯片: '算力芯片',
  CPU: '算力芯片',
  存储: '存储器件',
  光模块: '网络与光通信',
  交换机: '网络与光通信',
  液冷: '温控与电源',
  电力设备: '温控与电源',
  // 中游设施层
  AI服务器: '整机系统',
  数据中心: '算力设施',
  智算中心: '算力设施',
  算力调度平台: '算力网络与调度',
  // 下游服务层
  云算力: '算力服务',
  大模型平台: '模型与应用',
  AI应用企业: '模型与应用',
  终端应用场景: '模型与应用',
  行业客户: '行业客户',
};

// 每层内大类的展示顺序(按价值流方向)。
export const CATEGORY_ORDER: Record<string, string[]> = {
  上游基础层: ['算力芯片', '存储器件', '网络与光通信', '温控与电源'],
  中游设施层: ['整机系统', '算力设施', '算力网络与调度'],
  下游服务层: ['算力服务', '模型与应用', '行业客户'],
};

export const LAYER_LABEL_MAP: Record<string, string> = {
  基础层: '上游基础层',
  设施层: '中游设施层',
  服务层: '下游服务层',
  支撑生态层: '支撑生态层',
};

export const NODE_TYPE_LABELS: Record<string, string> = {
  Company: '企业',
  Product: '产品',
  ProductService: '产品/服务',
  Technology: '技术',
  Industry: '产业',
  IndustrySegment: '产业环节',
  ApplicationScenario: '应用场景',
  PolicyStandard: '政策/标准',
  Event: '事件',
  ControlPoint: '控制点',
  Region: '区域',
  企业: '企业',
  产品: '产品',
  技术: '技术',
};

export const EDGE_TYPE_LABELS: Record<string, string> = {
  PRODUCES: '生产/提供',
  SUPPLIES_TO: '供应给',
  DEPENDS_ON: '依赖',
  APPLIES_TO: '应用于',
  SERVES: '服务于',
  SUPPORTS: '支撑',
  AFFECTED_BY: '受影响',
  PARTNERS_WITH: '合作',
  INVESTS_IN: '投资',
  COMPETES_WITH: '竞争',
  CONTROLS: '掌握控制点',
  CONSTRAINS: '约束',
  CREATES_VALUE_FOR: '创造价值',
  supply: '供应',
  depend_on: '依赖',
  cooperate: '合作',
  compete: '竞争',
};

export const ANSWER_TYPE_LABELS: Record<string, string> = {
  entity_positioning: '产业定位',
  relation_query: '关系查询',
  evidence_query: '证据查询',
  industry_structure: '产业结构',
  商业价值分析: '商业价值分析',
  profit_pool_analysis: '利润池分析',
  control_point_analysis: '控制点分析',
  risk_analysis: '风险分析',
};
