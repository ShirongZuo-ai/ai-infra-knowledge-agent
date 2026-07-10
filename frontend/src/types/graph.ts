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
  | 'profit_pool_analysis'
  | 'control_point_analysis'
  | 'risk_analysis'
  | string;

export type AgentMode = 'rules' | 'deepseek';

export interface AgentPayload {
  question: string;
  answer_type: AgentAnswerType;
  answer: string;
  industry_boundary: IndustryBoundary;
  entities: GraphNode[];
  relations: GraphEdge[];
  evidence: EvidenceItem[];
  assessments: AssessmentItem[];
  profit_pool: AssessmentItem[];
  control_points: AssessmentItem[];
  risks: AssessmentItem[];
  limitations: string;
  // 后端在 DeepSeek 路径会回传实际使用的引擎："deepseek" 或回退时的 "rules_fallback"。
  mode?: string;
}

// DeepSeek 成功时结构与 AgentPayload 对齐；但调用失败回退时后端只返回
// qa_service 的简单结构（question/keywords/answer/matched_nodes/matched_edges/evidence + mode/limitations），
// 缺 answer_type/entities/relations/profit_pool 等字段，所以这里统一放宽为可选，交给前端 normalize 兜底。
export type RawAgentPayload = Partial<AgentPayload> & {
  matched_nodes?: GraphNode[];
  matched_edges?: GraphEdge[];
};

export interface AgentHistoryEntry {
  question: string;
  mode: AgentMode;
  result: AgentPayload;
}

export interface LayerGroup {
  layer: string;
  segments: SegmentGroup[];
  nodeCount: number;
  edgeCount: number;
}

export interface SegmentGroup {
  name: string;
  nodes: GraphNode[];
  edgeCount: number;
  typeGroups: EntityTypeGroup[];
}

export interface RelationSummaryItem {
  edgeId: string;
  label: string;
  counterpartId: string;
  counterpartName: string;
}

export interface MapEntity extends GraphNode {
  relationSummary: RelationSummaryItem[];
}

export interface EntityTypeGroup {
  type: string;
  label: string;
  nodes: MapEntity[];
}
