<template>
  <section class="agent-panel">
    <div class="panel-title">
      <div>
        <span class="eyebrow">Agent Demo</span>
        <h2>产业链问答</h2>
      </div>
      <el-tag effect="plain">规则版</el-tag>
    </div>

    <el-input
      v-model="question"
      :autosize="{ minRows: 3, maxRows: 5 }"
      type="textarea"
      placeholder="输入问题，例如：NVIDIA 在 AI 基建产业链中是什么位置？"
    />

    <div class="agent-panel__actions">
      <div class="agent-panel__examples">
        <el-button v-for="item in examples" :key="item" text @click="question = item">
          {{ item }}
        </el-button>
      </div>
      <el-button type="primary" :loading="loading" @click="$emit('ask', question)">提问</el-button>
    </div>

    <div v-if="result" class="agent-answer">
      <p class="agent-answer__text">{{ result.answer }}</p>

      <div v-if="result.keywords.length" class="agent-answer__keywords">
        <el-tag v-for="keyword in result.keywords" :key="keyword" size="small" effect="plain">
          {{ keyword }}
        </el-tag>
      </div>

      <el-divider content-position="left">相关实体</el-divider>
      <div class="agent-answer__nodes">
        <el-tag
          v-for="node in result.matched_nodes.slice(0, 8)"
          :key="node.id"
          class="clickable-tag"
          effect="plain"
          @click="$emit('selectNode', node.id)"
        >
          {{ node.name }}
        </el-tag>
        <el-empty v-if="result.matched_nodes.length === 0" :image-size="48" description="暂无匹配实体" />
      </div>

      <el-divider content-position="left">证据</el-divider>
      <EvidenceList :evidence="result.evidence" />
    </div>
  </section>
</template>

<script setup lang="ts">
import { ref } from 'vue';

import EvidenceList from '@/components/EvidenceList.vue';
import type { AskPayload } from '@/types/graph';

defineProps<{
  result: AskPayload | null;
  loading: boolean;
}>();

defineEmits<{
  ask: [question: string];
  selectNode: [nodeId: string];
}>();

const question = ref('NVIDIA 在 AI 基建产业链中是什么位置？');
const examples = ['GPU 和 AI 服务器是什么关系？', '数据中心依赖哪些技术？', '液冷技术有什么作用？'];
</script>
