<template>
  <div class="assessment-list">
    <article v-for="item in items" :key="item.id" class="assessment-card">
      <header>
        <strong>{{ resolveAssessmentSubject(item) }}</strong>
        <div class="assessment-card__tags">
          <el-tag size="small" effect="plain">{{ item.type }}</el-tag>
          <el-tag size="small" :type="levelTagType(item.value_level)" effect="dark">
            {{ item.display_value_level || item.value_level || '待确认' }}
          </el-tag>
          <el-tag v-if="item.status" size="small" effect="plain">{{ item.status }}</el-tag>
        </div>
      </header>
      <p>{{ compactText(item.summary) }}</p>
      <p v-if="item.basis" class="assessment-card__basis">依据：{{ item.basis }}</p>
      <p v-if="item.inherited_from_name || item.inherited_from" class="assessment-card__basis">
        继承来源：{{ item.inherited_from_name || resolveTargetName(item.inherited_from || '') }}
      </p>
      <p v-if="item.limitations" class="assessment-card__basis">局限：{{ item.limitations }}</p>

      <div v-if="resolveEvidence(item).length" class="assessment-card__evidence">
        <span>依据来源：</span>
        <a
          v-for="evidence in resolveEvidence(item)"
          :key="evidence.id"
          :href="evidence.url_or_page"
          target="_blank"
          rel="noopener noreferrer"
          @click.stop
        >
          {{ evidence.title || evidence.id }} ↗
        </a>
      </div>
    </article>
    <el-empty v-if="items.length === 0" :image-size="48" description="暂无数据" />
  </div>
</template>

<script setup lang="ts">
import type { AssessmentItem, EvidenceItem, GraphNode } from '@/types/graph';
import { compactText } from '@/utils/format';

const props = defineProps<{
  items: AssessmentItem[];
  nodesById?: Record<string, GraphNode>;
  evidenceById?: Record<string, EvidenceItem>;
}>();

function resolveTargetName(targetId: string) {
  return props.nodesById?.[targetId]?.name || targetId;
}

function resolveAssessmentSubject(item: AssessmentItem) {
  return item.source_entity_name || resolveTargetName(item.target_entity_id);
}

function resolveEvidence(item: AssessmentItem): EvidenceItem[] {
  if (!props.evidenceById) {
    return [];
  }
  return item.evidence_ids
    .map((id) => props.evidenceById?.[id])
    .filter((evidence): evidence is EvidenceItem => Boolean(evidence?.url_or_page));
}

function levelTagType(level: string): 'danger' | 'warning' | 'info' {
  if (level === '高') {
    return 'danger';
  }
  if (level === '中') {
    return 'warning';
  }
  return 'info';
}
</script>
