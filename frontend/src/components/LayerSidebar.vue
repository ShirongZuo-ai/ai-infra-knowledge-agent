<template>
  <aside class="layer-sidebar">
    <div class="panel-title">
      <div>
        <span class="eyebrow">产业链节点</span>
        <h2>分层目录</h2>
      </div>
      <el-tag effect="plain" round>{{ totalNodes }} 节点</el-tag>
    </div>

    <el-scrollbar class="layer-sidebar__scroll">
      <el-collapse v-model="activeLayers">
        <el-collapse-item v-for="group in layerGroups" :key="group.layer" :name="group.layer">
          <template #title>
            <div class="layer-sidebar__layer-title">
              <span>{{ group.layer }}</span>
              <el-badge :value="group.nodeCount" type="primary" />
            </div>
          </template>

          <template v-for="category in group.categories" :key="`${group.layer}-${category.name || '_flat'}`">
            <button
              v-if="category.name"
              type="button"
              class="category-heading category-heading--toggle"
              @click="toggleCategory(group.layer, category.name)"
            >
              <span>{{ category.name }}</span>
              <small>
                {{ category.nodeCount }}
                <el-icon class="segment-block__caret">
                  <component :is="isCategoryOpen(group.layer, category.name) ? ArrowUp : ArrowDown" />
                </el-icon>
              </small>
            </button>

            <div
              v-for="segment in category.segments"
              v-show="!category.name || isCategoryOpen(group.layer, category.name)"
              :key="`${group.layer}-${segment.name}`"
              class="segment-block"
              :class="{ 'segment-block--in-category': category.name }"
            >
            <button
              type="button"
              class="segment-block__header segment-block__toggle"
              @click="toggleSegment(group.layer, segment.name)"
            >
              <span>{{ segment.name }}</span>
              <small>
                {{ segment.nodes.length }} 个实体
                <el-icon class="segment-block__caret">
                  <component :is="isSegmentOpen(group.layer, segment.name) ? ArrowUp : ArrowDown" />
                </el-icon>
              </small>
            </button>

            <div v-show="isSegmentOpen(group.layer, segment.name)" class="segment-block__body">
              <div
                v-for="typeGroup in segment.typeGroups"
                :key="`${group.layer}-${segment.name}-${typeGroup.type}`"
                class="sidebar-type-group"
              >
                <button
                  type="button"
                  class="sidebar-type-group__header sidebar-type-group__toggle"
                  @click="toggleTypeGroup(group.layer, segment.name, typeGroup.type)"
                >
                  <span>{{ typeGroup.label }}</span>
                  <small>
                    {{ typeGroup.nodes.length }}
                    <el-icon class="segment-block__caret">
                      <component
                        :is="isTypeGroupOpen(group.layer, segment.name, typeGroup.type) ? ArrowUp : ArrowDown"
                      />
                    </el-icon>
                  </small>
                </button>

                <div
                  v-show="isTypeGroupOpen(group.layer, segment.name, typeGroup.type)"
                  class="sidebar-type-group__body"
                >
                  <button
                    v-for="node in typeGroup.nodes"
                    :key="node.id"
                    :ref="(element) => setNodeRef(node.id, element)"
                    class="node-list-item"
                    :class="{ 'is-active': node.id === selectedNodeId }"
                    type="button"
                    @click="$emit('selectNode', node.id)"
                  >
                    <span>{{ node.name }}</span>
                    <small>{{ formatNodeType(node.type) }}</small>
                  </button>
                </div>
              </div>
            </div>
            </div>
          </template>
        </el-collapse-item>
      </el-collapse>
    </el-scrollbar>
  </aside>
</template>

<script setup lang="ts">
import { ArrowDown, ArrowUp } from '@element-plus/icons-vue';
import { computed, nextTick, ref, watch } from 'vue';

import { SEGMENT_CATEGORY_MAP } from '@/config/app';
import type { LayerGroup } from '@/types/graph';
import { formatNodeType } from '@/utils/format';

const props = defineProps<{
  layerGroups: LayerGroup[];
  selectedNodeId: string;
}>();

defineEmits<{
  selectNode: [nodeId: string];
}>();

const activeLayers = ref<string[]>([]);
const openSegments = ref<Set<string>>(new Set());
// 大类默认全部展开;点击标题可收起该组环节。
const closedCategories = ref<Set<string>>(new Set());
const nodeRefs = new Map<string, HTMLElement>();

function categoryKey(layer: string, categoryName: string) {
  return `${layer}::${categoryName}`;
}

function isCategoryOpen(layer: string, categoryName: string) {
  return !closedCategories.value.has(categoryKey(layer, categoryName));
}

function toggleCategory(layer: string, categoryName: string) {
  const key = categoryKey(layer, categoryName);
  const next = new Set(closedCategories.value);
  if (next.has(key)) {
    next.delete(key);
  } else {
    next.add(key);
  }
  closedCategories.value = next;
}

function segmentKey(layer: string, segmentName: string) {
  return `${layer}::${segmentName}`;
}

function isSegmentOpen(layer: string, segmentName: string) {
  return openSegments.value.has(segmentKey(layer, segmentName));
}

function toggleSegment(layer: string, segmentName: string) {
  const key = segmentKey(layer, segmentName);
  const next = new Set(openSegments.value);
  if (next.has(key)) {
    next.delete(key);
  } else {
    next.add(key);
  }
  openSegments.value = next;
}

const openTypeGroups = ref<Set<string>>(new Set());

function typeGroupKey(layer: string, segmentName: string, type: string) {
  return `${layer}::${segmentName}::${type}`;
}

function isTypeGroupOpen(layer: string, segmentName: string, type: string) {
  return openTypeGroups.value.has(typeGroupKey(layer, segmentName, type));
}

function toggleTypeGroup(layer: string, segmentName: string, type: string) {
  const key = typeGroupKey(layer, segmentName, type);
  const next = new Set(openTypeGroups.value);
  if (next.has(key)) {
    next.delete(key);
  } else {
    next.add(key);
  }
  openTypeGroups.value = next;
}

const totalNodes = computed(() =>
  props.layerGroups.reduce((total, group) => total + group.nodeCount, 0),
);

watch(
  () => props.layerGroups,
  (groups) => {
    if (activeLayers.value.length === 0) {
      activeLayers.value = groups.map((group) => group.layer);
    }
  },
  { immediate: true },
);

watch(
  () => props.selectedNodeId,
  (nodeId) => {
    if (!nodeId) {
      return;
    }
    expandLayerForNode(nodeId);
    scrollSelectedNodeIntoView(nodeId);
  },
);

function setNodeRef(nodeId: string, element: Element | null) {
  if (element instanceof HTMLElement) {
    nodeRefs.set(nodeId, element);
    return;
  }
  nodeRefs.delete(nodeId);
}

function expandLayerForNode(nodeId: string) {
  for (const group of props.layerGroups) {
    for (const segment of group.segments) {
      const typeGroup = segment.typeGroups.find((item) => item.nodes.some((node) => node.id === nodeId));
      if (!typeGroup) {
        continue;
      }

      if (!activeLayers.value.includes(group.layer)) {
        activeLayers.value = [...activeLayers.value, group.layer];
      }

      // 若所在大类被收起,自动展开,否则滚动定位落空。
      const categoryName = SEGMENT_CATEGORY_MAP[segment.name];
      if (categoryName) {
        const catKey = categoryKey(group.layer, categoryName);
        if (closedCategories.value.has(catKey)) {
          const next = new Set(closedCategories.value);
          next.delete(catKey);
          closedCategories.value = next;
        }
      }

      const segKey = segmentKey(group.layer, segment.name);
      if (!openSegments.value.has(segKey)) {
        const next = new Set(openSegments.value);
        next.add(segKey);
        openSegments.value = next;
      }

      const typeKey = typeGroupKey(group.layer, segment.name, typeGroup.type);
      if (!openTypeGroups.value.has(typeKey)) {
        const next = new Set(openTypeGroups.value);
        next.add(typeKey);
        openTypeGroups.value = next;
      }
      return;
    }
  }
}

async function scrollSelectedNodeIntoView(nodeId: string) {
  await nextTick();
  nodeRefs.get(nodeId)?.scrollIntoView({
    behavior: 'smooth',
    block: 'center',
    inline: 'nearest',
  });
}
</script>
