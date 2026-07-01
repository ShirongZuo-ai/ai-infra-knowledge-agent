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

          <div v-for="segment in group.segments" :key="`${group.layer}-${segment.name}`" class="segment-block">
            <div class="segment-block__header">
              <span>{{ segment.name }}</span>
              <small>{{ segment.nodes.length }} 个实体</small>
            </div>
            <button
              v-for="node in segment.nodes"
              :key="node.id"
              class="node-list-item"
              :class="{ 'is-active': node.id === selectedNodeId }"
              type="button"
              @click="$emit('selectNode', node.id)"
            >
              <span>{{ node.name }}</span>
              <small>{{ formatNodeType(node.type) }}</small>
            </button>
          </div>
        </el-collapse-item>
      </el-collapse>
    </el-scrollbar>
  </aside>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';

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
</script>
