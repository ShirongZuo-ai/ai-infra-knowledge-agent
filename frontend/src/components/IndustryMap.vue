<template>
  <section class="industry-map">
    <div class="panel-title">
      <div>
        <span class="eyebrow">产业链地图</span>
        <h2>AI 基建分层作战图</h2>
      </div>
      <el-segmented v-model="displayMode" :options="displayOptions" />
    </div>

    <el-scrollbar class="industry-map__scroll">
      <div class="layer-board">
        <section v-for="group in layerGroups" :key="group.layer" class="layer-row">
          <div class="layer-row__label">
            <strong>{{ group.layer }}</strong>
            <span>{{ group.nodeCount }} 节点 / {{ group.edgeCount }} 关系</span>
          </div>

          <div class="segment-grid">
            <article
              v-for="segment in group.segments"
              :key="`${group.layer}-${segment.name}`"
              class="segment-card"
            >
              <header>
                <div>
                  <strong>{{ segment.name }}</strong>
                  <span>{{ segment.nodes.length }} 个实体</span>
                </div>
                <el-tag size="small" effect="plain">{{ segment.edgeCount }} 关系</el-tag>
              </header>

              <div class="segment-card__groups">
                <section
                  v-for="typeGroup in segment.typeGroups"
                  :key="`${segment.name}-${typeGroup.type}`"
                  class="entity-type-group"
                >
                  <header class="entity-type-group__header">
                    <span>{{ typeGroup.label }}</span>
                    <small>{{ typeGroup.nodes.length }}</small>
                  </header>

                  <div
                    class="entity-type-group__chips"
                    :class="{ 'is-compact': displayMode === '紧凑' }"
                  >
                    <button
                      v-for="node in visibleNodes(typeGroup.nodes)"
                      :key="node.id"
                      :ref="(element) => setNodeRef(node.id, element)"
                      class="entity-chip"
                      :class="{ 'is-active': node.id === selectedNodeId, 'is-unlinked': node.relationSummary.length === 0 }"
                      type="button"
                      @click="$emit('selectNode', node.id)"
                    >
                      <div class="entity-chip__name">{{ node.name }}</div>
                      <div v-if="node.relationSummary.length" class="entity-chip__relations">
                        {{ formatRelationSummary(node.relationSummary) }}
                      </div>
                      <div v-else class="entity-chip__relations entity-chip__relations--empty">
                        暂无关联
                      </div>
                    </button>
                  </div>
                </section>
              </div>
            </article>
          </div>
        </section>
      </div>
    </el-scrollbar>
  </section>
</template>

<script setup lang="ts">
import { nextTick, ref, watch } from 'vue';

import type { LayerGroup, MapEntity, RelationSummaryItem } from '@/types/graph';

const props = defineProps<{
  layerGroups: LayerGroup[];
  selectedNodeId: string;
}>();

defineEmits<{
  selectNode: [nodeId: string];
}>();

const displayMode = ref('标准');
const displayOptions = ['标准', '紧凑'];
const nodeRefs = new Map<string, HTMLElement>();

function formatRelationSummary(items: RelationSummaryItem[]) {
  const shown = items.slice(0, 3).map((item) => `${item.label} ${item.counterpartName}`);
  return items.length > shown.length
    ? `${shown.join(' · ')} 等 ${items.length} 项`
    : shown.join(' · ');
}

watch(
  () => props.selectedNodeId,
  (nodeId) => {
    if (!nodeId) {
      return;
    }
    scrollSelectedNodeIntoView(nodeId);
  },
);

watch(displayMode, () => {
  if (props.selectedNodeId) {
    scrollSelectedNodeIntoView(props.selectedNodeId);
  }
});

function visibleNodes(nodes: MapEntity[]) {
  const limit = displayMode.value === '紧凑' ? 6 : 12;
  const visible = nodes.slice(0, limit);

  if (!props.selectedNodeId || visible.some((node) => node.id === props.selectedNodeId)) {
    return visible;
  }

  const selected = nodes.find((node) => node.id === props.selectedNodeId);
  return selected ? [...visible, selected] : visible;
}

function setNodeRef(nodeId: string, element: Element | null) {
  if (element instanceof HTMLElement) {
    nodeRefs.set(nodeId, element);
    return;
  }
  nodeRefs.delete(nodeId);
}

async function scrollSelectedNodeIntoView(nodeId: string) {
  await nextTick();
  nodeRefs.get(nodeId)?.scrollIntoView({
    behavior: 'smooth',
    block: 'center',
    inline: 'center',
  });
}
</script>
