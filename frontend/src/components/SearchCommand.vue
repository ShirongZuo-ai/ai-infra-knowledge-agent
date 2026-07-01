<template>
  <section class="search-command">
    <el-input
      v-model="localQuery"
      clearable
      size="large"
      placeholder="搜索企业、技术、产品、环节或证据"
      @clear="handleClear"
      @keyup.enter="handleSearch"
    >
      <template #prefix>
        <el-icon><Search /></el-icon>
      </template>
      <template #append>
        <el-button :loading="loading" @click="handleSearch">搜索</el-button>
      </template>
    </el-input>

    <div v-if="result" class="search-command__result">
      <div class="search-command__summary">
        <span>搜索 “{{ result.query }}”</span>
        <small>{{ result.nodes.length }} 节点 / {{ result.edges.length }} 关系 / {{ result.evidence.length }} 证据</small>
      </div>
      <div class="search-command__chips">
        <el-tag
          v-for="node in result.nodes.slice(0, 8)"
          :key="node.id"
          class="clickable-tag"
          effect="plain"
          @click="$emit('selectNode', node.id)"
        >
          {{ node.name }}
        </el-tag>
        <el-empty
          v-if="result.nodes.length === 0 && result.edges.length === 0 && result.evidence.length === 0"
          :image-size="48"
          description="暂无匹配结果"
        />
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { Search } from '@element-plus/icons-vue';
import { ref, watch } from 'vue';

import type { SearchPayload } from '@/types/graph';

const props = defineProps<{
  query: string;
  result: SearchPayload | null;
  loading: boolean;
}>();

const emit = defineEmits<{
  search: [query: string];
  clear: [];
  selectNode: [nodeId: string];
}>();

const localQuery = ref(props.query);

watch(
  () => props.query,
  (value) => {
    localQuery.value = value;
  },
);

function handleSearch() {
  emit('search', localQuery.value);
}

function handleClear() {
  emit('clear');
}
</script>
