<template>
  <div class="evidence-list">
    <article v-for="item in evidence" :key="item.id" class="evidence-card">
      <header>
        <strong>{{ item.title || item.id }}</strong>
        <el-tag size="small" effect="plain">{{ item.source_type || '来源' }}</el-tag>
      </header>
      <p>{{ compactText(item.summary || item.description) }}</p>
      <footer>
        <span>{{ item.source_org || '未知机构' }}</span>
        <span>可信度 {{ formatScore(item.credibility_score) }}</span>
        <a
          v-if="item.url_or_page"
          :href="item.url_or_page"
          class="evidence-card__link"
          target="_blank"
          rel="noopener noreferrer"
          @click.stop
        >
          查看来源 ↗
        </a>
      </footer>
    </article>
    <el-empty v-if="evidence.length === 0" :image-size="56" description="暂无证据" />
  </div>
</template>

<script setup lang="ts">
import type { EvidenceItem } from '@/types/graph';
import { compactText, formatScore } from '@/utils/format';

defineProps<{
  evidence: EvidenceItem[];
}>();
</script>
