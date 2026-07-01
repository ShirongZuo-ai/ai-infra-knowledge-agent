<template>
  <aside class="detail-panel">
    <div class="panel-title">
      <div>
        <span class="eyebrow">节点详情</span>
        <h2>{{ node?.name || '未选择节点' }}</h2>
      </div>
      <el-tag v-if="node" effect="dark">{{ formatNodeType(node.type) }}</el-tag>
    </div>

    <el-skeleton v-if="loading" :rows="8" animated />
    <el-empty v-else-if="!detail" :image-size="80" description="请选择左侧或图谱中的节点" />

    <template v-else>
      <div class="detail-panel__section">
        <p class="detail-panel__summary">
          {{ compactText(detail.node.summary || detail.node.description) }}
        </p>
        <div class="meta-grid">
          <div>
            <span>层级</span>
            <strong>{{ detail.node.layer || '未标注' }}</strong>
          </div>
          <div>
            <span>环节</span>
            <strong>{{ detail.node.segment || '未标注' }}</strong>
          </div>
          <div>
            <span>上游</span>
            <strong>{{ detail.upstream_nodes.length }}</strong>
          </div>
          <div>
            <span>下游</span>
            <strong>{{ detail.downstream_nodes.length }}</strong>
          </div>
        </div>
      </div>

      <el-tabs v-model="activeTab" class="compact-tabs">
        <el-tab-pane label="关系" name="relations">
          <div class="relation-list">
            <article v-for="edge in detail.related_edges" :key="edge.id" class="relation-card">
              <header>
                <el-tag size="small">{{ formatEdgeType(edge.type, edge.name) }}</el-tag>
                <span>可信度 {{ formatScore(edge.confidence) }}</span>
              </header>
              <div class="relation-card__path">
                <strong>{{ resolveEndpointName(edge.source) }}</strong>
                <span>-></span>
                <strong>{{ resolveEndpointName(edge.target) }}</strong>
              </div>
              <p>{{ compactText(edge.summary || edge.description) }}</p>
            </article>
            <el-empty v-if="detail.related_edges.length === 0" :image-size="56" description="暂无关系" />
          </div>
        </el-tab-pane>
        <el-tab-pane label="证据" name="evidence">
          <EvidenceList :evidence="detail.evidence" />
        </el-tab-pane>
      </el-tabs>
    </template>
  </aside>
</template>

<script setup lang="ts">
import { ref } from 'vue';

import EvidenceList from '@/components/EvidenceList.vue';
import type { GraphNode, NodeDetailPayload } from '@/types/graph';
import { compactText, formatEdgeType, formatNodeType, formatScore } from '@/utils/format';

const props = defineProps<{
  node: GraphNode | null;
  detail: NodeDetailPayload | null;
  loading: boolean;
}>();

const activeTab = ref('relations');

function resolveEndpointName(nodeId: string) {
  const detail = props.detail;
  if (!detail) {
    return nodeId;
  }

  if (detail.node.id === nodeId) {
    return detail.node.name || nodeId;
  }

  const relatedNode = [...detail.upstream_nodes, ...detail.downstream_nodes].find(
    (node) => node.id === nodeId,
  );

  return relatedNode?.name || nodeId;
}
</script>
