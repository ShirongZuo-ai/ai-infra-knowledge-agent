export type EntityType =
  | 'Company'
  | 'Product'
  | 'ProductService'
  | 'Technology'
  | 'Industry'
  | 'IndustrySegment'
  | 'ApplicationScenario'
  | 'PolicyStandard'
  | 'Event'
  | 'ControlPoint'
  | 'Region'
  | string;

export type LayerName = '上游基础层' | '中游设施层' | '下游服务层' | '支撑生态层' | string;

export interface GraphNode {
  id: string;
  name: string;
  type: EntityType;
  layer: LayerName;
  segment: string;
  summary: string;
  description: string;
  evidence_ids: string[];
  [key: string]: unknown;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  type: string;
  name: string;
  summary: string;
  description: string;
  confidence?: number | string;
  evidence_ids: string[];
  [key: string]: unknown;
}

export interface EvidenceItem {
  id: string;
  title: string;
  source_type: string;
  source_org: string;
  summary: string;
  description: string;
  related_node_ids: string[];
  credibility_score?: number | string;
  publish_date?: string;
  url_or_page?: string;
  [key: string]: unknown;
}

export interface GraphPayload {
  nodes: GraphNode[];
  edges: GraphEdge[];
  evidence: EvidenceItem[];
  // /api/graph 会带上全量分析判断，用于地图/树状视图直接挂价值标记。
  assessments?: AssessmentItem[];
}

export interface NodeDetailPayload {
  node: GraphNode;
  related_edges: GraphEdge[];
  upstream_nodes: GraphNode[];
  downstream_nodes: GraphNode[];
  evidence: EvidenceItem[];
  // 后端在实体有分析判断（利润池/控制点等）时会带上，前端用于画像的「分析判断」分面。
  assessments?: AssessmentItem[];
}

export interface SearchPayload {
  query: string;
  nodes: GraphNode[];
  edges: GraphEdge[];
  evidence: EvidenceItem[];
}

export interface HealthPayload {
  status: string;
  node_count: number;
  edge_count: number;
  evidence_count: number;
}

export interface AskPayload {
  question: string;
  keywords: string[];
  answer: string;
  matched_nodes: GraphNode[];
  matched_edges: GraphEdge[];
  evidence: EvidenceItem[];
}

export interface AssessmentItem {
  id: string;
  target_entity_id: string;
  type: string;
  value_level: string;
  score?: number | string;
  summary: string;
  basis: string;
  evidence_ids: string[];
  display_value_level?: string;
  source_entity_id?: string;
  source_entity_name?: string;
  inherited_from?: string;
  inherited_from_name?: string;
  relation_to_subject?: string;
  status?: string;
  limitations?: string;
  evidence_count?: number;
  [key: string]: unknown;
}

export interface IndustryBoundary {
  industry: string;
  layer: string | string[];
  segment: string | string[];
  entity_type: string | string[];
  industry_chain: string;
  industry_segment: string[];
  technology: string[];
  product_service: string[];
  company: string[];
}

export type AgentAnswerType =
  | 'entity_positioning'
  | 'relation_query'
  | 'evidence_query'
  | 'industry_structure'
  | '综合产业分析'
  | '商业价值分析'
  | 'profit_pool_analysis'
  | 'control_point_analysis'
  | 'risk_analysis'
  | string;

export type AgentMode = 'rules' | 'deepseek';

export interface BusinessValueDimension {
  dimension_key: string;
  label: string;
  supported: boolean;
  score?: number | null;
  normalized_score?: number | null;
  value_level?: string;
  weight?: number;
  assessment_count?: number;
  evidence_count?: number;
  summary?: string;
  basis?: string;
  assessment_ids?: string[];
  evidence_ids?: string[];
  source_scope?: string;
  inherited_from?: string[];
  status?: string;
  limitations?: string;
}

export interface BusinessValuePayload {
  score: number;
  grade: string;
  confidence: string;
  summary: string;
  dimensions?: Record<string, BusinessValueDimension>;
  core_dimensions?: BusinessValueDimension[];
  auxiliary_dimensions?: BusinessValueDimension[];
  strengths: string[];
  risks: string[];
  recommendation: string;
  scope: string;
  inherited_from: string[];
  evidence_ids?: string[];
  assessment_count?: number;
  evidence_count?: number;
  limitations: string;
}

export interface AgentPayload {
  question: string;
  mode?: 'deepseek' | 'rules' | 'rules_fallback' | string;
  answer_type: AgentAnswerType;
  answer: string;
  industry_boundary: IndustryBoundary;
  entities: GraphNode[];
  relations: GraphEdge[];
  evidence: EvidenceItem[];
  assessments: AssessmentItem[];
  value_role?: AssessmentItem[];
  profit_pool: AssessmentItem[];
  control_points: AssessmentItem[];
  market_opportunity?: AssessmentItem[];
  entry_barriers?: AssessmentItem[];
  domestic_substitution?: AssessmentItem[];
  cooperation_value?: AssessmentItem[];
  risks: AssessmentItem[];
  business_value?: BusinessValuePayload | null;
  analysis_dimensions?: {
    positioning: boolean;
    upstream_downstream: boolean;
    evidence_supported: boolean;
    profit_pool_supported: boolean;
    control_point_supported: boolean;
    market_opportunity_supported?: boolean;
    entry_barrier_supported?: boolean;
    business_value_supported?: boolean;
  };
  limitations: string;
}

export interface AgentHistoryEntry {
  question: string;
  mode: AgentMode;
  // 乐观渲染:用户消息先上屏(result 为 null 表示等待中),回答到达后填充;失败时写 error。
  result: AgentPayload | null;
  error?: string;
}

// 产业大类:层与环节之间的分组(如 上游基础层→算力芯片→GPU)。
// name 为空串表示该层不分大类(如支撑生态层),界面按平铺渲染。
export interface CategoryGroup {
  name: string;
  segments: SegmentGroup[];
  nodeCount: number;
}

export interface LayerGroup {
  layer: string;
  segments: SegmentGroup[];
  categories: CategoryGroup[];
  nodeCount: number;
  edgeCount: number;
}

export interface SegmentGroup {
  name: string;
  nodes: GraphNode[];
  edgeCount: number;
  typeGroups: EntityTypeGroup[];
  // 该环节对应 IndustrySegment 节点上的分析判断（利润池/控制点等），用于价值标记。
  segmentNodeId?: string;
  assessments?: AssessmentItem[];
}

export interface RelationSummaryItem {
  edgeId: string;
  label: string;
  counterpartId: string;
  counterpartName: string;
}

export interface MapEntity extends GraphNode {
  relationSummary: RelationSummaryItem[];
  assessments?: AssessmentItem[];
}

export interface EntityTypeGroup {
  type: string;
  label: string;
  nodes: MapEntity[];
}
