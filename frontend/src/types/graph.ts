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
}
