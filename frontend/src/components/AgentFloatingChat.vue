<template>
  <div class="agent-float">
    <transition name="agent-float-panel">
      <section v-if="open" class="agent-float__panel">
        <header class="agent-float__header">
          <div>
            <span class="eyebrow">Agent Demo</span>
            <h2>产业链问答</h2>
          </div>
          <div class="agent-float__header-actions">
            <el-tag effect="plain" size="small" type="success">DeepSeek 智能分析</el-tag>
            <button type="button" class="agent-float__close" @click="open = false">
              <el-icon><Close /></el-icon>
            </button>
          </div>
        </header>

        <div v-if="contextNode" class="agent-float__context">
          <span>当前图谱选中</span>
          <el-tag size="small" closable @close="contextNode = null">{{ contextNode.name }}</el-tag>
        </div>

        <div ref="messagesRef" class="agent-float__messages">
          <div v-if="history.length === 0" class="agent-float__empty">
            <p>问点什么吧，比如：</p>
            <el-button v-for="item in examples" :key="item" text size="small" @click="fillDraft(item)">
              {{ item }}
            </el-button>
          </div>

          <div v-for="(entry, index) in history" :key="index" class="agent-float__exchange">
            <div class="agent-float__bubble agent-float__bubble--user">{{ entry.question }}</div>

            <!-- 等待中:用户消息已上屏,DeepSeek 生成中 -->
            <div
              v-if="!entry.result && !entry.error"
              class="agent-float__bubble agent-float__bubble--assistant agent-float__bubble--loading"
            >
              DeepSeek 分析中…
            </div>

            <!-- 请求失败 -->
            <div v-else-if="!entry.result" class="agent-float__bubble agent-float__bubble--assistant">
              <el-tag size="small" type="danger" effect="plain">请求失败</el-tag>
              <p class="agent-answer__text">{{ entry.error }}</p>
            </div>

            <div v-else class="agent-float__bubble agent-float__bubble--assistant">
              <div class="agent-answer__meta">
                <el-tag size="small" type="primary" effect="plain">
                  {{ formatAnswerType(entry.result.answer_type) }}
                </el-tag>
                <el-tag size="small" effect="plain" :type="engineTagType(entry)">
                  {{ engineLabel(entry) }}
                </el-tag>
              </div>
              <p class="agent-answer__text">{{ entry.result.answer }}</p>

              <button type="button" class="agent-float__detail-toggle" @click="toggleDetail(index)">
                {{ isDetailOpen(index) ? '收起详情 ▲' : '查看详情 ▼' }}
              </button>

              <div v-if="isDetailOpen(index)" class="agent-float__detail">
                <template v-if="entry.result.business_value">
                  <el-divider content-position="left">商业价值分析</el-divider>
                  <article class="business-value-card">
                    <header class="business-value-card__summary">
                      <div class="business-value-card__score">
                        <span class="business-value-card__label">综合商业价值</span>
                        <strong>
                          {{ businessValueScoreText(entry.result.business_value.score) }}
                          <small v-if="typeof entry.result.business_value.score === 'number'">/100</small>
                        </strong>
                      </div>
                      <div class="business-value-card__badges">
                        <el-tag size="small" type="success">等级 {{ entry.result.business_value.grade }}</el-tag>
                        <el-tag size="small" effect="plain">置信度 {{ entry.result.business_value.confidence }}</el-tag>
                        <el-tag size="small" effect="plain">{{ businessScopeLabel(entry.result.business_value.scope) }}</el-tag>
                      </div>
                    </header>
                    <p v-if="entry.result.business_value.summary">{{ entry.result.business_value.summary }}</p>

                    <div v-if="entry.result.business_value.strengths.length" class="business-value-card__section">
                      <span>价值来源</span>
                      <el-tag v-for="item in entry.result.business_value.strengths" :key="item" size="small" effect="plain">
                        {{ item }}
                      </el-tag>
                    </div>

                    <div v-if="entry.result.business_value.risks.length" class="business-value-card__section">
                      <span>主要风险</span>
                      <el-tag v-for="item in entry.result.business_value.risks" :key="item" size="small" type="warning" effect="plain">
                        {{ item }}
                      </el-tag>
                    </div>

                    <p v-if="entry.result.business_value.recommendation" class="business-value-card__recommendation">
                      建议：{{ entry.result.business_value.recommendation }}
                    </p>

                    <div v-if="entry.result.business_value.core_dimensions?.length" class="business-value-card__dimensions">
                      <h3>四项核心分析</h3>
                      <article
                        v-for="dimension in entry.result.business_value.core_dimensions"
                        :key="dimension.dimension_key"
                        class="business-dimension-card"
                        :class="{ 'business-dimension-card--risk': dimension.dimension_key === 'risks' }"
                      >
                        <header>
                          <strong>{{ dimension.label }}</strong>
                          <div class="business-dimension-card__tags">
                            <el-tag size="small" :type="dimensionTagType(dimension)" effect="plain">
                              {{ dimension.value_level || dimensionScoreText(dimension) }}
                            </el-tag>
                            <el-tag size="small" effect="plain">{{ dimension.status || '初步判断' }}</el-tag>
                          </div>
                        </header>
                        <p v-if="dimension.summary">{{ dimension.summary }}</p>
                        <p v-if="dimension.basis" class="business-dimension-card__basis">依据：{{ dimension.basis }}</p>
                        <footer>
                          <span>{{ sourceScopeLabel(dimension.source_scope) }}</span>
                          <span>证据 {{ dimension.evidence_count ?? dimension.evidence_ids?.length ?? 0 }}</span>
                          <span v-if="dimension.inherited_from?.length">继承自：{{ dimension.inherited_from.join('、') }}</span>
                        </footer>
                        <p v-if="dimension.limitations" class="business-dimension-card__limitations">
                          {{ dimension.limitations }}
                        </p>
                      </article>
                    </div>

                    <details v-if="entry.result.business_value.auxiliary_dimensions?.length" class="business-value-card__details">
                      <summary>辅助维度</summary>
                      <div class="business-value-card__aux-grid">
                        <article
                          v-for="dimension in entry.result.business_value.auxiliary_dimensions"
                          :key="dimension.dimension_key"
                          class="business-dimension-card business-dimension-card--aux"
                        >
                          <header>
                            <strong>{{ dimension.label }}</strong>
                            <el-tag size="small" effect="plain">{{ dimension.value_level || dimensionScoreText(dimension) }}</el-tag>
                          </header>
                          <p v-if="dimension.summary">{{ dimension.summary }}</p>
                          <footer>
                            <span>{{ sourceScopeLabel(dimension.source_scope) }}</span>
                            <span>证据 {{ dimension.evidence_count ?? dimension.evidence_ids?.length ?? 0 }}</span>
                          </footer>
                        </article>
                      </div>
                    </details>

                    <footer class="business-value-card__meta">
                      <span v-if="entry.result.business_value.inherited_from.length">
                        继承来源：{{ entry.result.business_value.inherited_from.join('、') }}
                      </span>
                      <span>Assessment {{ entry.result.business_value.assessment_count || 0 }}</span>
                      <span>Evidence {{ entry.result.business_value.evidence_count || entry.result.business_value.evidence_ids?.length || 0 }}</span>
                    </footer>

                    <details v-if="entry.result.business_value.limitations" class="business-value-card__details">
                      <summary>局限说明</summary>
                      <p class="business-value-card__limitations">{{ entry.result.business_value.limitations }}</p>
                    </details>
                  </article>
                </template>

                <template v-if="!entry.result.business_value && entry.result.profit_pool.length">
                  <el-divider content-position="left">利润池</el-divider>
                  <AssessmentList
                    :items="entry.result.profit_pool"
                    :nodes-by-id="nodesById(entry)"
                    :evidence-by-id="evidenceById(entry)"
                  />
                </template>

                <template v-if="!entry.result.business_value && entry.result.control_points.length">
                  <el-divider content-position="left">控制点</el-divider>
                  <AssessmentList
                    :items="entry.result.control_points"
                    :nodes-by-id="nodesById(entry)"
                    :evidence-by-id="evidenceById(entry)"
                  />
                </template>

                <template v-if="!entry.result.business_value && entry.result.entry_barriers?.length">
                  <el-divider content-position="left">进入壁垒</el-divider>
                  <AssessmentList
                    :items="entry.result.entry_barriers"
                    :nodes-by-id="nodesById(entry)"
                    :evidence-by-id="evidenceById(entry)"
                  />
                </template>

                <template v-if="!entry.result.business_value && entry.result.market_opportunity?.length">
                  <el-divider content-position="left">市场空间</el-divider>
                  <AssessmentList
                    :items="entry.result.market_opportunity"
                    :nodes-by-id="nodesById(entry)"
                    :evidence-by-id="evidenceById(entry)"
                  />
                </template>

                <template v-if="!entry.result.business_value && entry.result.domestic_substitution?.length">
                  <el-divider content-position="left">国产替代</el-divider>
                  <AssessmentList
                    :items="entry.result.domestic_substitution"
                    :nodes-by-id="nodesById(entry)"
                    :evidence-by-id="evidenceById(entry)"
                  />
                </template>

                <template v-if="!entry.result.business_value && entry.result.cooperation_value?.length">
                  <el-divider content-position="left">合作价值</el-divider>
                  <AssessmentList
                    :items="entry.result.cooperation_value"
                    :nodes-by-id="nodesById(entry)"
                    :evidence-by-id="evidenceById(entry)"
                  />
                </template>

                <template v-if="!entry.result.business_value && entry.result.risks.length">
                  <el-divider content-position="left">风险</el-divider>
                  <AssessmentList
                    :items="entry.result.risks"
                    :nodes-by-id="nodesById(entry)"
                    :evidence-by-id="evidenceById(entry)"
                  />
                </template>

                <el-divider content-position="left">相关实体</el-divider>
                <div class="agent-answer__nodes">
                  <el-tag
                    v-for="node in entry.result.entities.slice(0, 8)"
                    :key="node.id"
                    class="clickable-tag"
                    effect="plain"
                    @click="$emit('selectNode', node.id)"
                  >
                    {{ node.name }}
                  </el-tag>
                  <el-empty v-if="entry.result.entities.length === 0" :image-size="40" description="暂无匹配实体" />
                </div>

                <template v-if="entry.result.relations.length">
                  <el-divider content-position="left">相关关系</el-divider>
                  <div class="relation-list">
                    <article v-for="edge in entry.result.relations.slice(0, 5)" :key="edge.id" class="relation-card">
                      <header>
                        <el-tag size="small">{{ formatEdgeType(edge.type, edge.name) }}</el-tag>
                      </header>
                      <div class="relation-card__path">
                        <strong>{{ resolveNodeName(entry, edge.source) }}</strong>
                        <span>-></span>
                        <strong>{{ resolveNodeName(entry, edge.target) }}</strong>
                      </div>
                      <p>{{ compactText(edge.summary || edge.description) }}</p>
                    </article>
                  </div>
                </template>

                <template v-if="showGenericAssessments(entry)">
                  <el-divider content-position="left">分析判断</el-divider>
                  <AssessmentList
                    :items="entry.result.assessments"
                    :nodes-by-id="nodesById(entry)"
                    :evidence-by-id="evidenceById(entry)"
                  />
                </template>

                <el-divider content-position="left">
                  证据
                  <span v-if="entry.result.evidence.length > EVIDENCE_LIMIT" class="agent-answer__evidence-count">
                    （显示 {{ EVIDENCE_LIMIT }} / {{ entry.result.evidence.length }} 条）
                  </span>
                </el-divider>
                <EvidenceList :evidence="entry.result.evidence.slice(0, EVIDENCE_LIMIT)" />

                <p v-if="entry.result.limitations" class="agent-answer__limitations">
                  {{ entry.result.limitations }}
                </p>
              </div>
            </div>
          </div>

        </div>

        <div class="agent-float__composer">
          <el-input v-model="draft" placeholder="输入问题，回车发送" @keyup.enter="handleSubmit" />
          <el-button type="primary" :loading="loading" @click="handleSubmit">发送</el-button>
        </div>
      </section>
    </transition>

    <button type="button" class="agent-float__trigger" :class="{ 'is-open': open }" @click="open = !open">
      <el-icon :size="22"><Close v-if="open" /><ChatDotRound v-else /></el-icon>
    </button>
  </div>
</template>

<script setup lang="ts">
import { ChatDotRound, Close } from '@element-plus/icons-vue';
import { computed, nextTick, ref, watch } from 'vue';

import AssessmentList from '@/components/AssessmentList.vue';
import EvidenceList from '@/components/EvidenceList.vue';
import type { AgentHistoryEntry, BusinessValueDimension, EvidenceItem, GraphNode } from '@/types/graph';
import { compactText, entitySubject, formatAnswerType, formatEdgeType } from '@/utils/format';

const props = defineProps<{
  history: AgentHistoryEntry[];
  loading: boolean;
  selectedNode: GraphNode | null;
}>();

const emit = defineEmits<{
  ask: [question: string];
  selectNode: [nodeId: string];
}>();

const EVIDENCE_LIMIT = 6;

const open = ref(false);
const draft = ref('');

// 问答统一走 DeepSeek；后端未配密钥/调用失败时自动回退规则检索，
// 此时回答上会标注橙色「DeepSeek→规则回退」，limitations 里带具体原因。
function engineLabel(entry: AgentHistoryEntry) {
  if (entry.result?.mode === 'deepseek') {
    return 'DeepSeek';
  }
  if (entry.result?.mode === 'rules_fallback') {
    return 'DeepSeek→规则回退';
  }
  return '规则版';
}

function engineTagType(entry: AgentHistoryEntry) {
  if (entry.result?.mode === 'deepseek') {
    return 'success';
  }
  if (entry.result?.mode === 'rules_fallback') {
    return 'warning';
  }
  return 'info';
}
const messagesRef = ref<HTMLElement>();
const openDetailIndex = ref<number | null>(null);
// 只是"当前打开面板时选中的节点"这个提示 chip，不代表后端真的知道这个上下文——
// 实际是把节点名拼进问题文本里一起发过去的，见 buildQuestion()。
const contextNode = ref<GraphNode | null>(null);

// 选中实体时，示例问题跟着实体走；否则给一组通用问题。
const examples = computed(() => {
  const node = contextNode.value;
  if (node) {
    const subject = entitySubject(node.type);
    return [
      `关于${node.name}：${subject}为什么重要？`,
      `关于${node.name}：它和哪些实体有上下游关系？`,
      `关于${node.name}：相关证据在哪里？`,
    ];
  }
  return ['GPU 和 AI 服务器是什么关系？', '哪些环节属于高利润池？', 'AI 服务器环节有哪些控制点？'];
});

watch(open, (value) => {
  if (value) {
    contextNode.value = props.selectedNode;
  }
});

watch(
  () => props.selectedNode,
  (node) => {
    if (open.value) {
      contextNode.value = node;
    }
  },
);

watch(
  () => props.history.length,
  async (length) => {
    if (length === 0) {
      return;
    }
    // 详情默认收起，用户自己点"查看详情"才展开——不要每来一条新回答就自动摊开一大段。
    await nextTick();
    messagesRef.value?.scrollTo({ top: messagesRef.value.scrollHeight, behavior: 'smooth' });
  },
);

function buildQuestion(raw: string) {
  const trimmed = raw.trim();
  if (!trimmed) {
    return '';
  }
  if (contextNode.value && shouldUseContextSubject(trimmed)) {
    return `关于${contextNode.value.name}：${trimmed}`;
  }
  return trimmed;
}

function shouldUseContextSubject(question: string) {
  const compact = question.replace(/\s+/g, '');
  if (!contextNode.value || compact.includes(contextNode.value.name.replace(/\s+/g, ''))) {
    return false;
  }
  const hasExplicitAsciiEntity = /[A-Za-z][A-Za-z0-9-]{1,}/.test(question);
  const explicitTerms = [
    'AI芯片',
    'GPU',
    'HBM',
    'CUDA',
    'AI服务器',
    '数据中心',
    '智算中心',
    '云算力',
    '大模型',
    'AI基建产业链',
    'AI基建行业',
    '整个AI基建',
    '产业链',
    '整个产业链',
    '全产业链',
    '产业整体',
    '行业整体',
    '整体商业价值',
    '整体价值',
    '液冷',
    '浪潮信息',
    'NVIDIA',
  ];
  if (hasExplicitAsciiEntity || explicitTerms.some((term) => compact.includes(term))) {
    return false;
  }
  return /^(它|其|该|这个|这|商业价值|价值|风险|控制点|利润池|值得|值不值得|未来|ROI|投资回报)/.test(compact);
}

function submit(raw: string) {
  const question = buildQuestion(raw);
  if (!question) {
    return;
  }
  emit('ask', question);
  draft.value = '';
}

function handleSubmit() {
  submit(draft.value);
}

// 点击示例/推荐问题：只填入输入框，由用户确认后再发送（避免误触直接调用 AI）。
function fillDraft(question: string) {
  draft.value = question;
}

// 供外部（实体画像的推荐问题）调用：打开面板并把问题填入输入框。
function openWithDraft(question: string) {
  open.value = true;
  draft.value = question.trim();
}

defineExpose({ openWithDraft });

function toggleDetail(index: number) {
  openDetailIndex.value = openDetailIndex.value === index ? null : index;
}

function isDetailOpen(index: number) {
  return openDetailIndex.value === index;
}

function nodesById(entry: AgentHistoryEntry): Record<string, GraphNode> {
  const map: Record<string, GraphNode> = {};
  for (const node of entry.result?.entities ?? []) {
    map[node.id] = node;
  }
  return map;
}

function evidenceById(entry: AgentHistoryEntry): Record<string, EvidenceItem> {
  const map: Record<string, EvidenceItem> = {};
  for (const item of entry.result?.evidence ?? []) {
    map[item.id] = item;
  }
  return map;
}

function resolveNodeName(entry: AgentHistoryEntry, nodeId: string) {
  return nodesById(entry)[nodeId]?.name || nodeId;
}

function showGenericAssessments(entry: AgentHistoryEntry) {
  if (!entry.result) {
    return false;
  }
  const {
    assessments,
    profit_pool,
    control_points,
    market_opportunity,
    entry_barriers,
    domestic_substitution,
    cooperation_value,
    risks,
  } = entry.result;
  return (
    assessments.length > 0 &&
    !profit_pool.length &&
    !control_points.length &&
    !(market_opportunity?.length) &&
    !(entry_barriers?.length) &&
    !(domestic_substitution?.length) &&
    !(cooperation_value?.length) &&
    !risks.length
  );
}

function businessScopeLabel(scope: string) {
  if (scope === 'entity') {
    return '节点直接评估';
  }
  if (scope === 'segment') {
    return '继承产业环节';
  }
  return '评估范围待确认';
}

function businessValueScoreText(score?: number | null) {
  return typeof score === 'number' ? `${score}` : '待明确';
}

function sourceScopeLabel(scope?: string) {
  if (scope === 'entity') {
    return '节点直接评估';
  }
  if (scope === 'segment') {
    return '继承产业环节';
  }
  return '来源待验证';
}

function dimensionScoreText(dimension: BusinessValueDimension) {
  if (typeof dimension.normalized_score === 'number') {
    return `${dimension.normalized_score}`;
  }
  if (typeof dimension.score === 'number') {
    return `${dimension.score}`;
  }
  return '待验证';
}

function dimensionTagType(dimension: BusinessValueDimension): 'success' | 'warning' | 'danger' | 'info' {
  const score = dimension.normalized_score ?? dimension.score;
  if (dimension.dimension_key === 'risks') {
    if (typeof score === 'number' && score >= 70) {
      return 'danger';
    }
    if (typeof score === 'number' && score >= 55) {
      return 'warning';
    }
    return 'info';
  }
  if (typeof score === 'number' && score >= 70) {
    return 'success';
  }
  if (typeof score === 'number' && score >= 55) {
    return 'warning';
  }
  return 'info';
}
</script>
