import { computed, ref } from 'vue';

import { askAgent, getGraph, getHealth, getNodeDetail, searchGraph } from '@/api/graph';
import type {
  AgentHistoryEntry,
  AgentMode,
  GraphNode,
  GraphPayload,
  HealthPayload,
  NodeDetailPayload,
  SearchPayload,
} from '@/types/graph';
import { buildIndustryMap, buildTaxonomy } from '@/utils/graph';

const EMPTY_GRAPH: GraphPayload = {
  nodes: [],
  edges: [],
  evidence: [],
};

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

  // v3 产业地图:层→L1→L2→实体卡片。
  const mapLayers = computed(() => buildIndustryMap(graph.value));
  // v3 主链路分组:层→L1→L2→L3→叶子,供拆解树/目录使用。
  const taxonomy = computed(() => buildTaxonomy(graph.value));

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
    layers: mapLayers.value.length,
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

  // 问答统一走 DeepSeek（后端失败时自动富结构回退，result.mode 标记实际引擎）。
  async function ask(question: string, mode: AgentMode = 'deepseek') {
    const value = question.trim();
    if (!value) {
      return;
    }

    // 乐观渲染:用户消息立即上屏(result=null 显示"思考中"),回答到达后原位填充。
    const entry: AgentHistoryEntry = { question: value, mode, result: null };
    agentHistory.value.push(entry);
    asking.value = true;
    try {
      // /api/agent 两种模式（含 deepseek 失败回退）都返回富结构，result.mode 标记实际引擎。
      entry.result = await askAgent(value, mode);
    } catch (error) {
      entry.error = error instanceof Error ? error.message : '请求失败，请稍后重试';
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
    mapLayers,
    taxonomy,
    metrics,
    initialize,
    selectNode,
    runSearch,
    clearSearch,
    ask,
    findNodeById,
  };
}
