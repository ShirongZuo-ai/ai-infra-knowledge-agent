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
            <el-tag effect="plain" size="small" :type="mode === 'deepseek' ? 'success' : 'info'">
              {{ mode === 'deepseek' ? 'DeepSeek' : '规则版' }}
            </el-tag>
            <button type="button" class="agent-float__close" @click="open = false">
              <el-icon><Close /></el-icon>
            </button>
          </div>
        </header>

        <div v-if="contextNode" class="agent-float__context">
          <span>当前上下文</span>
          <el-tag size="small" closable @close="contextNode = null">{{ contextNode.name }}</el-tag>
        </div>

        <div ref="messagesRef" class="agent-float__messages">
          <div v-if="history.length === 0" class="agent-float__empty">
            <p>问点什么吧，比如：</p>
            <el-button v-for="item in examples" :key="item" text size="small" @click="submit(item)">
              {{ item }}
            </el-button>
          </div>

          <div v-for="(entry, index) in history" :key="index" class="agent-float__exchange">
            <div class="agent-float__bubble agent-float__bubble--user">{{ entry.question }}</div>

            <div class="agent-float__bubble agent-float__bubble--assistant">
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
                <template v-if="entry.result.profit_pool.length">
                  <el-divider content-position="left">利润池</el-divider>
                  <AssessmentList
                    :items="entry.result.profit_pool"
                    :nodes-by-id="nodesById(entry)"
                    :evidence-by-id="evidenceById(entry)"
                  />
                </template>

                <template v-if="entry.result.control_points.length">
                  <el-divider content-position="left">控制点</el-divider>
                  <AssessmentList
                    :items="entry.result.control_points"
                    :nodes-by-id="nodesById(entry)"
                    :evidence-by-id="evidenceById(entry)"
                  />
                </template>

                <template v-if="entry.result.entry_barriers?.length">
                  <el-divider content-position="left">进入壁垒</el-divider>
                  <AssessmentList
                    :items="entry.result.entry_barriers"
                    :nodes-by-id="nodesById(entry)"
                    :evidence-by-id="evidenceById(entry)"
                  />
                </template>

                <template v-if="entry.result.market_opportunity?.length">
                  <el-divider content-position="left">市场空间</el-divider>
                  <AssessmentList
                    :items="entry.result.market_opportunity"
                    :nodes-by-id="nodesById(entry)"
                    :evidence-by-id="evidenceById(entry)"
                  />
                </template>

                <template v-if="entry.result.domestic_substitution?.length">
                  <el-divider content-position="left">国产替代</el-divider>
                  <AssessmentList
                    :items="entry.result.domestic_substitution"
                    :nodes-by-id="nodesById(entry)"
                    :evidence-by-id="evidenceById(entry)"
                  />
                </template>

                <template v-if="entry.result.cooperation_value?.length">
                  <el-divider content-position="left">合作价值</el-divider>
                  <AssessmentList
                    :items="entry.result.cooperation_value"
                    :nodes-by-id="nodesById(entry)"
                    :evidence-by-id="evidenceById(entry)"
                  />
                </template>

                <template v-if="entry.result.risks.length">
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

          <div v-if="loading" class="agent-float__bubble agent-float__bubble--assistant agent-float__bubble--loading">
            思考中…
          </div>
        </div>

        <div class="agent-float__toolbar">
          <el-segmented v-model="mode" :options="modeOptions" size="small" />
          <span class="agent-float__hint">{{ modeHint }}</span>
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
import type { AgentHistoryEntry, AgentMode, EvidenceItem, GraphNode } from '@/types/graph';
import { compactText, entitySubject, formatAnswerType, formatEdgeType } from '@/utils/format';

const props = defineProps<{
  history: AgentHistoryEntry[];
  loading: boolean;
  selectedNode: GraphNode | null;
}>();

const emit = defineEmits<{
  ask: [question: string, mode: AgentMode];
  selectNode: [nodeId: string];
}>();

const EVIDENCE_LIMIT = 6;

const open = ref(false);
const draft = ref('');
// 默认走 DeepSeek 智能分析；后端未配密钥/调用失败时会自动回退规则版（回答上会标注）。
const mode = ref<AgentMode>('deepseek');

const modeOptions = [
  { label: '规则版', value: 'rules' },
  { label: 'DeepSeek', value: 'deepseek' },
];

const modeHint = computed(() =>
  mode.value === 'deepseek'
    ? 'AI 智能分析：基于图谱检索结果由 DeepSeek 生成，较慢，需后端配置密钥'
    : '本地规则检索：即时、离线可用',
);

// 每条回答标注实际生效的引擎：DeepSeek 成功 / 回退规则 / 纯规则版。
function engineLabel(entry: AgentHistoryEntry) {
  if (entry.result.mode === 'deepseek') {
    return 'DeepSeek';
  }
  if (entry.result.mode === 'rules_fallback') {
    return 'DeepSeek→规则回退';
  }
  return '规则版';
}

function engineTagType(entry: AgentHistoryEntry) {
  if (entry.result.mode === 'deepseek') {
    return 'success';
  }
  if (entry.result.mode === 'rules_fallback') {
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
  if (contextNode.value && !trimmed.includes(contextNode.value.name)) {
    return `关于${contextNode.value.name}：${trimmed}`;
  }
  return trimmed;
}

function submit(raw: string) {
  const question = buildQuestion(raw);
  if (!question) {
    return;
  }
  emit('ask', question, mode.value);
  draft.value = '';
}

function handleSubmit() {
  submit(draft.value);
}

// 供外部（实体画像的推荐问题）调用：打开面板并直接提问。
// 传入的问题已带实体名，这里不再走 buildQuestion 二次拼接。
function openAndAsk(question: string) {
  open.value = true;
  const value = question.trim();
  if (!value) {
    return;
  }
  emit('ask', value, mode.value);
}

defineExpose({ openAndAsk });

function toggleDetail(index: number) {
  openDetailIndex.value = openDetailIndex.value === index ? null : index;
}

function isDetailOpen(index: number) {
  return openDetailIndex.value === index;
}

function nodesById(entry: AgentHistoryEntry): Record<string, GraphNode> {
  const map: Record<string, GraphNode> = {};
  for (const node of entry.result.entities) {
    map[node.id] = node;
  }
  return map;
}

function evidenceById(entry: AgentHistoryEntry): Record<string, EvidenceItem> {
  const map: Record<string, EvidenceItem> = {};
  for (const item of entry.result.evidence) {
    map[item.id] = item;
  }
  return map;
}

function resolveNodeName(entry: AgentHistoryEntry, nodeId: string) {
  return nodesById(entry)[nodeId]?.name || nodeId;
}

function showGenericAssessments(entry: AgentHistoryEntry) {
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
</script>
