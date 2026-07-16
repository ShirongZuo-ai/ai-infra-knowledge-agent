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
  // v3 主链路三级产业节点(层→node_l1→node_l2→node_l3→产品→企业)
  node_l1?: string;
  node_l2?: string;
  node_l3?: string;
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
export type RetrievalMode = 'graph_only' | 'graph_web';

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
  score: number | null;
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
  // v2 问答管道:LLM 意图识别结果,前端据此提供"在图谱中查看"联动。
  intent?: { intent: string; entity_ids: string[]; pair_ids: string[] };
  impact_scope?: unknown;
  relation_paths?: unknown;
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

export interface DecisionConstraints {
  company_capabilities?: string[];
  budget_level?: string;
  risk_preference?: string;
  time_horizon?: string;
}

export interface DecisionRequestPayload {
  question: string;
  scenario?: 'market_entry';
  retrieval_mode?: RetrievalMode;
  constraints?: DecisionConstraints;
}

export interface DecisionDimensionScore {
  score: number | null;
  level: 'high' | 'medium' | 'low' | 'unknown' | string;
  basis: string;
  evidence_ids: string[];
  assessment_ids: string[];
}

export interface CandidateSegment {
  id: string;
  name: string;
  layer: string;
  segment: string;
  node_l1?: string;
  node_l2?: string;
  node_l3?: string;
  summary: string;
  score: number;
  rank_basis: string;
  dimension_scores: Record<string, DecisionDimensionScore>;
  assessment_ids: string[];
  evidence_ids: string[];
  strengths: string[];
  risks: string[];
}

export interface WebSourceItem {
  title: string;
  url: string;
  domain: string;
  snippet: string;
  published_at: string | null;
  accessed_at: string;
  query: string;
}

export interface DecisionRecommendation {
  target_id?: string;
  target_name?: string;
  priority?: string;
  score?: number;
  summary?: string;
  basis?: string;
}

export interface DecisionPayload {
  question: string;
  scenario: 'market_entry' | string;
  retrieval_mode_requested: RetrievalMode;
  retrieval_mode_used: RetrievalMode;
  answer: string;
  decision_summary: string;
  industry_boundary: Record<string, unknown>;
  candidate_segments: CandidateSegment[];
  candidate_entities: GraphNode[];
  relations: GraphEdge[];
  evidence: EvidenceItem[];
  web_sources: WebSourceItem[];
  profit_pool: AssessmentItem[];
  control_points: AssessmentItem[];
  risk_factors: AssessmentItem[];
  assumptions: string[];
  recommendation: DecisionRecommendation;
  next_actions: string[];
  confidence: {
    level: string;
    score: number;
    basis: string[];
    breakdown?: ConfidenceBreakdown;
  };
  confidence_breakdown?: ConfidenceBreakdown;
  web_search?: WebSearchStatus;
  limitations: string[];
  trace: {
    matched_entity_ids: string[];
    matched_relation_ids: string[];
    matched_evidence_ids: string[];
    matched_assessment_ids: string[];
  };
}

export interface ConfidenceBreakdown {
  base: number;
  evidence: number;
  assessment: number;
  external_search: number;
  limitation_penalty: number;
  missing_dimensions: string[];
  final_score: number;
}

export interface WebSearchAttempt {
  provider: string;
  status: 'success' | 'partial' | 'timeout' | 'empty' | 'error' | 'cancelled' | string;
  result_count: number;
  elapsed_ms: number;
  query?: string;
  error_type?: string;
  error?: string;
}

export interface WebSearchStatus {
  status: 'success' | 'partial' | 'degraded' | 'timeout' | 'skipped' | string;
  elapsed_ms: number;
  timed_out: boolean;
  source_count: number;
  attempts: WebSearchAttempt[];
}

// ===== v3 主链路分组:层 → L1 → L2 → L3 → 叶子(产品/企业) =====
// 递归结构,固定四级(layer/l1/l2/l3);叶子实体只挂在 l3 层。
export type TaxonomyLevel = 'layer' | 'l1' | 'l2' | 'l3';

// L3 叶子:一个产品/服务,以及生产它的企业(企业挂在产品下,对应文档 L3→产品→企业)。
export interface TaxonomyLeaf {
  node: GraphNode; // 产品/服务,或未挂到产品的企业
  companies: GraphNode[]; // 生产该产品的企业(node 本身是企业时为空)
}

export interface TaxonomyGroup {
  key: string; // 唯一路径 key,如 "上游基础层/计算芯片/GPU"
  name: string;
  level: TaxonomyLevel;
  children: TaxonomyGroup[]; // 下一级分组(l3 为空)
  leaves: TaxonomyLeaf[]; // L3 叶子:产品(带旗下企业)+ 未挂产品的散装企业,仅 l3 有
  nodeCount: number; // 该子树下实体总数(产品+企业)
}

// ===== NetworkX 链路查询(/api/analysis/path) =====
export interface AnalysisNodeBrief {
  id: string;
  name: string;
  type: string;
  layer: string;
  summary: string;
}

export interface PathStep {
  source: AnalysisNodeBrief;
  target: AnalysisNodeBrief;
  relation_type: string;
  relation_name: string;
  summary: string;
  // forward=边的真实方向与行进方向一致;reverse=相反(A <-[支撑]- B 表示 B 支撑 A)。
  direction?: 'forward' | 'reverse';
}

export interface PathItem {
  nodes: AnalysisNodeBrief[];
  steps: PathStep[];
  length: number;
}

export interface ReachItem extends AnalysisNodeBrief {
  via: string;
  via_id: string;
  relation_type: string;
  relation_name: string;
}

export interface ReachPayload {
  ok: boolean;
  node: AnalysisNodeBrief;
  direction: 'upstream' | 'downstream';
  levels: ReachItem[][];
  total: number;
}

export interface PathsPayload {
  ok: boolean;
  source: AnalysisNodeBrief;
  target: AnalysisNodeBrief;
  paths: PathItem[];
  message?: string;
}

// ===== v3 产业地图:层 → L1 分区 → L2 卡片 → 实体(按类型分组) =====
export interface MapL2Card {
  key: string;
  name: string;
  nodeId?: string; // 对应 L2 IndustryNode,点击可查看环节画像
  assessments?: AssessmentItem[]; // 环节级价值标记(利润池/控制点等)
  typeGroups: EntityTypeGroup[];
  entityCount: number;
}

export interface MapL1Group {
  key: string;
  name: string;
  nodeId?: string;
  cards: MapL2Card[];
  entityCount: number;
}

export interface MapLayerRow {
  layer: string;
  groups: MapL1Group[];
  entityCount: number;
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
