import { request } from '@/api/http';
import type {
  AgentPayload,
  AskPayload,
  GraphPayload,
  HealthPayload,
  NodeDetailPayload,
  RawAgentPayload,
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

export function askAgent(question: string) {
  return request<AgentPayload>('/api/agent', {
    method: 'POST',
    body: JSON.stringify({ question }),
  });
}

// DeepSeek 智能分析：走 /api/ask 的 deepseek 模式。成功返回富结构（同 AgentPayload），
// 失败时后端会回退成简单结构，所以用 RawAgentPayload 承接，由 composable 做 normalize。
export function askDeepseek(question: string) {
  return request<RawAgentPayload>('/api/ask', {
    method: 'POST',
    body: JSON.stringify({ question, mode: 'deepseek' }),
  });
}
