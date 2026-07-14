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
        <section v-for="row in layers" :key="row.layer" class="layer-row">
          <div class="layer-row__label">
            <strong>{{ row.layer }}</strong>
            <span>{{ row.entityCount }} 个实体</span>
          </div>

          <div class="category-flow">
            <!-- L1 分区 -->
            <section v-for="group in row.groups" :key="group.key" class="category-block">
              <header class="category-block__title">
                <button
                  v-if="group.nodeId"
                  type="button"
                  class="map-node-link"
                  :class="{ 'is-active': group.nodeId === selectedNodeId }"
                  @click="$emit('selectNode', group.nodeId)"
                >
                  {{ group.name }}
                </button>
                <template v-else>{{ group.name }}</template>
                <small>{{ group.entityCount }} 实体</small>
              </header>

              <div class="segment-grid">
                <!-- L2 卡片 -->
                <article v-for="card in group.cards" :key="card.key" class="segment-card">
                  <header>
                    <div>
                      <button
                        v-if="card.nodeId"
                        type="button"
                        class="map-node-link map-node-link--strong"
                        :class="{ 'is-active': card.nodeId === selectedNodeId }"
                        @click="$emit('selectNode', card.nodeId)"
                      >
                        {{ card.name }}
                      </button>
                      <strong v-else>{{ card.name }}</strong>
                      <span>{{ card.entityCount }} 个实体</span>
                    </div>
                  </header>

                  <!-- 商业价值标记:环节级利润池/控制点/进入壁垒等 -->
                  <div v-if="cardBadges(card).length" class="value-badges">
                    <span
                      v-for="item in cardBadges(card)"
                      :key="item.id"
                      class="value-badge"
                      :class="levelClass(item.value_level)"
                      :title="`${item.type}（${item.value_level}）：${item.summary}`"
                    >
                      {{ item.type }}·{{ item.value_level || '待评' }}
                    </span>
                  </div>

                  <div class="segment-card__groups">
                    <section
                      v-for="typeGroup in card.typeGroups"
                      :key="`${card.key}-${typeGroup.type}`"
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
                          <div v-if="chipBadges(node).length" class="entity-chip__values">
                            <span
                              v-for="item in chipBadges(node)"
                              :key="item.id"
                              class="value-badge value-badge--mini"
                              :class="levelClass(item.value_level)"
                              :title="`${item.type}（${item.value_level}）：${item.summary}`"
                            >
                              {{ item.type }}·{{ item.value_level || '待评' }}
                            </span>
                          </div>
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
        </section>
      </div>
    </el-scrollbar>
  </section>
</template>

<script setup lang="ts">
import { nextTick, ref, watch } from 'vue';

import type { MapEntity, MapL2Card, MapLayerRow, RelationSummaryItem } from '@/types/graph';
import { topAssessments } from '@/utils/graph';

const props = defineProps<{
  layers: MapLayerRow[];
  selectedNodeId: string;
}>();

defineEmits<{
  selectNode: [nodeId: string];
}>();

const displayMode = ref('标准');
const displayOptions = ['标准', '紧凑'];
const nodeRefs = new Map<string, HTMLElement>();

// 环节卡片最多亮 3 个价值标记，实体 chip 最多 2 个，避免密集恐惧。
function cardBadges(card: MapL2Card) {
  return topAssessments(card.assessments, 3);
}

function chipBadges(node: MapEntity) {
  return topAssessments(node.assessments, 2);
}

function levelClass(level: string) {
  if (['高', '强'].some((k) => level?.includes(k))) {
    return 'level--high';
  }
  if (['低', '弱'].some((k) => level?.includes(k))) {
    return 'level--low';
  }
  return 'level--mid';
}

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
