export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '';

export const LAYER_ORDER = ['上游基础层', '中游设施层', '下游服务层', '支撑生态层'];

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
  IndustryNode: '产业环节',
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
  // v3 结构关系
  HAS_SUBNODE: '包含下级环节',
  PART_OF_NODE: '属于环节',
  HAS_PRODUCT: '对应产品',
  HAS_COMPANY: '对应企业',
  // v3 业务/技术关系
  PRODUCES: '生产/提供',
  PROVIDES_PRODUCT: '提供产品',
  USES_TECHNOLOGY: '采用技术',
  R_AND_D: '研发',
  R_AND_D_TECHNOLOGY: '研发技术',
  SELLS_TO: '销售给',
  USES: '使用',
  DISTRIBUTES_FOR: '分销/代理',
  SUPPORTS_NODE: '支撑环节',
  SUPPORTS_PRODUCT: '支撑产品',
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
