import { computed, ref } from 'vue';

import { askAgent, askDeepseek, getGraph, getHealth, getNodeDetail, searchGraph } from '@/api/graph';
import type {
  AgentHistoryEntry,
  AgentMode,
  AgentPayload,
  GraphNode,
  GraphPayload,
  HealthPayload,
  IndustryBoundary,
  NodeDetailPayload,
  RawAgentPayload,
  SearchPayload,
} from '@/types/graph';
import { groupByLayer } from '@/utils/graph';

const EMPTY_GRAPH: GraphPayload = {
  nodes: [],
  edges: [],
  evidence: [],
};

const EMPTY_BOUNDARY: IndustryBoundary = {
  industry: 'AI基建',
  layer: [],
  segment: [],
  entity_type: [],
  industry_chain: '',
  industry_segment: [],
  technology: [],
  product_service: [],
  company: [],
};

// DeepSeek 回退时后端只给简单结构（缺 entities/relations/profit_pool 等），
// 这里补齐所有数组字段，避免富界面在 .length / .slice 上崩溃；
// entities/relations 缺失时退回 matched_nodes/matched_edges。
function normalizeAgentResult(raw: RawAgentPayload): AgentPayload {
  return {
    question: raw.question ?? '',
    answer_type: raw.answer_type ?? '',
    answer: raw.answer ?? '',
    industry_boundary: raw.industry_boundary ?? EMPTY_BOUNDARY,
    entities: raw.entities ?? raw.matched_nodes ?? [],
    relations: raw.relations ?? raw.matched_edges ?? [],
    evidence: raw.evidence ?? [],
    assessments: raw.assessments ?? [],
    profit_pool: raw.profit_pool ?? [],
    control_points: raw.control_points ?? [],
    risks: raw.risks ?? [],
    limitations: raw.limitations ?? '',
    mode: raw.mode,
  };
}

export function useGraphWorkbench() {
  const loading = ref(false);
  const searching = ref(false);
  const detailLoading = ref(false);
  const asking = ref(false);
  const health = ref<HealthPayload | null>(null);
  const graph = ref<GraphPayload>(EMPTY_GRAPH);
  const selectedNodeId = ref('');
  const nodeDetail = ref<NodeDetailPayload | null>(null);
  const searchQuery = ref('');
  const searchResult = ref<SearchPayload | null>(null);
  const agentHistory = ref<AgentHistoryEntry[]>([]);

  const layerGroups = computed(() => groupByLayer(graph.value));

  const selectedNode = computed(() => {
    if (nodeDetail.value?.node) {
      return nodeDetail.value.node;
    }
    return graph.value.nodes.find((node) => node.id === selectedNodeId.value) || null;
  });

  const metrics = computed(() => ({
    nodes: graph.value.nodes.length,
    edges: graph.value.edges.length,
    evidence: graph.value.evidence.length,
    layers: layerGroups.value.length,
  }));

  async function initialize() {
    loading.value = true;
    try {
      const [healthPayload, graphPayload] = await Promise.all([getHealth().catch(() => null), getGraph()]);
      health.value = healthPayload;
      graph.value = graphPayload;

      if (graphPayload.nodes.length > 0) {
        await selectNode(graphPayload.nodes[0].id);
      }
    } finally {
      loading.value = false;
    }
  }

  async function selectNode(nodeId: string) {
    selectedNodeId.value = nodeId;
    detailLoading.value = true;
    try {
      nodeDetail.value = await getNodeDetail(nodeId);
    } finally {
      detailLoading.value = false;
    }
  }

  async function runSearch(query = searchQuery.value) {
    const keyword = query.trim();
    searchQuery.value = keyword;
    if (!keyword) {
      searchResult.value = null;
      return;
    }

    searching.value = true;
    try {
      searchResult.value = await searchGraph(keyword);
    } finally {
      searching.value = false;
    }
  }

  function clearSearch() {
    searchQuery.value = '';
    searchResult.value = null;
  }

  async function ask(question: string, mode: AgentMode = 'rules') {
    const value = question.trim();
    if (!value) {
      return;
    }

    asking.value = true;
    try {
      const raw = mode === 'deepseek' ? await askDeepseek(value) : await askAgent(value);
      agentHistory.value.push({ question: value, mode, result: normalizeAgentResult(raw) });
    } finally {
      asking.value = false;
    }
  }

  function findNodeById(nodeId: string): GraphNode | undefined {
    return graph.value.nodes.find((node) => node.id === nodeId);
  }

  return {
    loading,
    searching,
    detailLoading,
    asking,
    health,
    graph,
    selectedNode,
    selectedNodeId,
    nodeDetail,
    searchQuery,
    searchResult,
    agentHistory,
    layerGroups,
    metrics,
    initialize,
    selectNode,
    runSearch,
    clearSearch,
    ask,
    findNodeById,
  };
}
