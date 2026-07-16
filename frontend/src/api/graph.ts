import { request } from '@/api/http';
import type {
  AgentPayload,
  AskPayload,
  DecisionPayload,
  DecisionRequestPayload,
  GraphPayload,
  HealthPayload,
  NodeDetailPayload,
  PathsPayload,
  ReachPayload,
  SearchPayload,
} from '@/types/graph';

export function getHealth() {
  return request<HealthPayload>('/api/health', { silent: true });
}

export function getGraph() {
  return request<GraphPayload>('/api/graph');
}

export function getNodeDetail(nodeId: string) {
  return request<NodeDetailPayload>(`/api/node/${encodeURIComponent(nodeId)}`);
}

export function searchGraph(query: string) {
  return request<SearchPayload>(`/api/search?q=${encodeURIComponent(query)}`);
}

export function askQuestion(question: string) {
  return request<AskPayload>('/api/ask', {
    method: 'POST',
    body: JSON.stringify({ question }),
  });
}

// 问答统一走 /api/agent：mode 为 rules / deepseek，两种模式（含 deepseek 失败回退）都返回富结构。
export function askAgent(question: string, mode = 'deepseek') {
  return request<AgentPayload>('/api/agent', {
    method: 'POST',
    body: JSON.stringify({ question, mode }),
  });
}

// NetworkX 链路查询:两主体之间的关系路径(最短 + 备选)。
export function getAnalysisPath(source: string, target: string, k = 3) {
  const params = new URLSearchParams({ source, target, k: String(k) });
  return request<PathsPayload>(`/api/analysis/path?${params.toString()}`);
}

// 上下游影响范围:沿业务流多跳追溯(问答联动图谱)。
export function getAnalysisReach(node: string, direction: 'upstream' | 'downstream', depth = 3) {
  const params = new URLSearchParams({ node, direction, depth: String(depth) });
  return request<ReachPayload>(`/api/analysis/reach?${params.toString()}`);
}

export function runDecisionAnalysis(payload: DecisionRequestPayload, signal?: AbortSignal) {
  return request<DecisionPayload>('/api/decision-analysis', {
    method: 'POST',
    body: JSON.stringify(payload),
    signal,
  });
}
