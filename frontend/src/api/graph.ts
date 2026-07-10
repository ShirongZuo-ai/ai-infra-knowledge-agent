import { request } from '@/api/http';
import type {
  AgentPayload,
  AskPayload,
  GraphPayload,
  HealthPayload,
  NodeDetailPayload,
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
