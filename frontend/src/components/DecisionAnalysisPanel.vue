<template>
  <section class="decision-panel">
    <div class="decision-panel__fixed">
      <div class="panel-title decision-title">
        <div>
          <span class="eyebrow">Week 3</span>
          <h2>战略决策</h2>
        </div>
        <el-segmented v-model="retrievalMode" :options="retrievalOptions" />
      </div>
      <div class="decision-mode-state">
        <el-tag :type="retrievalMode === 'graph_web' ? 'primary' : 'info'" effect="light">
          当前选择：{{ selectedModeLabel }}
        </el-tag>
      </div>

      <el-input
        v-model="question"
        type="textarea"
        :rows="2"
        resize="none"
        placeholder="输入企业进入 AI 基建产业链的决策问题"
      />

      <div class="demo-questions">
        <el-button
          v-for="item in visibleDemoQuestions"
          :key="item"
          text
          size="small"
          @click="applyQuestion(item)"
        >
          {{ item }}
        </el-button>
        <el-button text size="small" @click="showAllDemoQuestions = !showAllDemoQuestions">
          {{ showAllDemoQuestions ? '收起' : '展开更多' }}
        </el-button>
      </div>

      <div class="constraint-grid">
        <el-select v-model="capabilities" multiple collapse-tags collapse-tags-tooltip placeholder="企业能力">
          <el-option label="软件开发" value="软件开发" />
          <el-option label="系统集成" value="系统集成" />
          <el-option label="芯片设计" value="芯片设计" />
          <el-option label="硬件制造" value="硬件制造" />
          <el-option label="运维服务" value="运维服务" />
          <el-option label="渠道销售" value="渠道销售" />
        </el-select>
        <el-select v-model="budgetLevel" placeholder="预算等级">
          <el-option label="低预算" value="low" />
          <el-option label="中等预算" value="medium" />
          <el-option label="高预算" value="high" />
        </el-select>
        <el-select v-model="riskPreference" placeholder="风险偏好">
          <el-option label="保守" value="conservative" />
          <el-option label="均衡" value="balanced" />
          <el-option label="进取" value="aggressive" />
        </el-select>
        <el-select v-model="timeHorizon" placeholder="时间周期">
          <el-option label="短期" value="short" />
          <el-option label="中期" value="medium" />
          <el-option label="长期" value="long" />
        </el-select>
      </div>

      <div class="decision-actions">
        <el-button type="primary" :loading="loading" @click="submit">生成决策分析</el-button>
      </div>

      <el-alert v-if="error" type="error" show-icon :closable="false" :title="error" />
    </div>

    <div class="decision-panel__result-scroll">
      <el-empty v-if="!result && !loading" description="生成后将在这里展示分析正文、依据、外部来源和 Trace。" />
      <el-skeleton v-if="loading" :rows="8" animated />

      <div v-if="result" class="decision-result">
        <el-alert
          v-if="modeState === 'graph_web_success'"
          type="success"
          show-icon
          :closable="false"
          title="已结合产业图谱与互联网信息完成分析。"
        />
        <el-alert
          v-if="modeState === 'graph_web_downgraded'"
          type="warning"
          show-icon
          :closable="false"
          title="外部检索暂未成功，本次已使用产业图谱完成分析。"
        />

        <section class="decision-summary">
          <div class="decision-summary__main">
            <span class="eyebrow">核心建议</span>
            <h3>推荐进入环节：{{ result.recommendation?.target_name || '数据不足' }}</h3>
            <p>{{ humanSummary }}</p>
            <p class="decision-summary__basis">置信度原因：{{ confidenceReason }}</p>
            <div class="decision-mode-result">
              <el-tag effect="plain">请求模式：{{ modeLabel(result.retrieval_mode_requested) }}</el-tag>
              <el-tag :type="result.retrieval_mode_used === 'graph_web' ? 'success' : 'info'" effect="plain">
                实际模式：{{ modeLabel(result.retrieval_mode_used) }}
              </el-tag>
            </div>
          </div>
          <el-tag class="decision-summary__confidence" :type="confidenceType" size="large">
            置信度：{{ levelLabel(result.confidence?.level) }} · {{ Math.round((result.confidence?.score || 0) * 100) }}%
          </el-tag>
        </section>

        <section class="reason-panel">
          <h4>推理依据</h4>
          <div class="reason-grid">
            <article v-for="item in reasoningSections" :key="item.title" class="reasoning-card">
              <strong>{{ item.title }}</strong>
              <p>{{ item.text }}</p>
            </article>
          </div>
        </section>

        <section class="candidate-section">
          <h4>候选环节对比</h4>
          <div class="candidate-table-scroll">
            <el-table :data="candidateSegments" class="candidate-table" size="small">
              <el-table-column prop="name" label="环节名称" min-width="140" />
              <el-table-column prop="score" label="综合等级" width="86" />
              <el-table-column label="能力匹配" width="92">
                <template #default="{ row }">{{ dimensionLevel(row, 'capability_fit') }}</template>
              </el-table-column>
              <el-table-column label="利润池" width="82">
                <template #default="{ row }">{{ dimensionLevel(row, 'profit_pool') }}</template>
              </el-table-column>
              <el-table-column label="控制点" width="82">
                <template #default="{ row }">{{ dimensionLevel(row, 'control_points') }}</template>
              </el-table-column>
              <el-table-column label="进入壁垒" width="92">
                <template #default="{ row }">{{ dimensionLevel(row, 'entry_barriers') }}</template>
              </el-table-column>
              <el-table-column label="上游风险" width="92">
                <template #default="{ row }">{{ dimensionLevel(row, 'upstream_dependency_risk') }}</template>
              </el-table-column>
              <el-table-column label="证据完整度" width="104">
                <template #default="{ row }">{{ dimensionLevel(row, 'evidence_completeness') }}</template>
              </el-table-column>
              <el-table-column label="推荐理由 / 不推荐理由" min-width="230">
                <template #default="{ row }">
                  <div class="compact-list">
                    <span>推荐理由：{{ row.strengths?.join('、') || '当前优势证据不足' }}</span>
                    <span>不推荐理由：{{ row.risks?.join('、') || '未形成强风险判断' }}</span>
                  </div>
                </template>
              </el-table-column>
            </el-table>
          </div>
        </section>

        <section class="decision-columns">
          <div>
            <h4>图谱证据</h4>
            <ul>
              <li v-for="item in evidenceItems.slice(0, 6)" :key="item.id">
                <strong>{{ item.id }}</strong> {{ item.title }}
              </li>
            </ul>
          </div>
          <div>
            <h4>Assessment</h4>
            <ul>
              <li v-for="item in assessmentPreview" :key="item.id">
                <strong>{{ item.id }}</strong> {{ item.type }} · {{ item.value_level || '数据不足' }}
              </li>
            </ul>
          </div>
        </section>

        <section v-if="shouldShowWebSources" class="web-sources">
          <h4>外部来源</h4>
          <a
            v-for="source in webSources"
            :key="source.url || source.title"
            class="source-card"
            :href="source.url"
            target="_blank"
            rel="noreferrer"
          >
            <strong>{{ source.title || source.domain || '外部来源' }}</strong>
            <span>{{ source.domain || '未知来源' }}</span>
            <small>{{ source.snippet || '暂无摘要' }}</small>
            <small>检索时间：{{ formatAccessedAt(source.accessed_at) }}</small>
          </a>
        </section>

        <section class="limitations">
          <h4>数据局限与下一步</h4>
          <p v-for="item in humanLimitations" :key="item">{{ item }}</p>
          <p v-for="item in nextActions" :key="item">{{ item }}</p>
        </section>

        <el-collapse class="trace-panel">
          <el-collapse-item title="Trace" name="trace">
            <p v-for="item in traceEntries" :key="item.label">
              <strong>{{ item.label }}</strong> {{ item.value || '无' }}
            </p>
          </el-collapse-item>
        </el-collapse>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';

import { runDecisionAnalysis } from '@/api/graph';
import type { CandidateSegment, DecisionPayload, RetrievalMode } from '@/types/graph';

const demoQuestions = [
  '一家具有软件开发和系统集成能力、预算中等的企业，准备进入 AI 基建产业链，应该优先进入哪个环节？',
  '为什么一家资金有限的新进入者不适合直接进入 GPU 芯片环节？',
  '如果企业选择进入 AI 服务器环节，需要具备哪些能力和上游资源？',
  'AI 基建产业链中，哪些控制点最影响新进入者的成功率？',
  '从利润池、进入壁垒和供应链风险看，哪些细分环节更适合新进入者？',
  '仅根据当前图谱，我们还缺少哪些信息才能做出更可靠的进入决策？',
];

const retrievalOptions = [
  { label: '基础模式', value: 'graph_only' },
  { label: '升级模式', value: 'graph_web' },
];

const question = ref(demoQuestions[0]);
const retrievalMode = ref<RetrievalMode>('graph_only');
const capabilities = ref<string[]>([]);
const budgetLevel = ref('medium');
const riskPreference = ref('balanced');
const timeHorizon = ref('medium');
const loading = ref(false);
const error = ref('');
const result = ref<DecisionPayload | null>(null);
const showAllDemoQuestions = ref(false);
const activeRequestId = ref(0);
let activeController: AbortController | null = null;

const dimensionLabels: Record<string, string> = {
  capability_fit: '企业能力匹配度',
  profit_pool: '利润池吸引力',
  control_points: '关键控制点',
  entry_barriers: '进入壁垒',
  upstream_dependency_risk: '上游依赖风险',
  competition_risk: '竞争风险',
  evidence_completeness: '证据完整度',
};

const levelLabels: Record<string, string> = {
  high: '高',
  medium: '中',
  low: '低',
  unknown: '数据不足',
};

const selectedModeLabel = computed(() => (
  retrievalMode.value === 'graph_web'
    ? '升级模式：产业图谱 + 互联网信息'
    : '基础模式：仅产业图谱'
));

const confidenceType = computed(() => {
  if (result.value?.confidence.level === 'high') return 'success';
  if (result.value?.confidence.level === 'medium') return 'warning';
  return 'danger';
});

const candidateSegments = computed(() => result.value?.candidate_segments || []);
const evidenceItems = computed(() => result.value?.evidence || []);
const webSources = computed(() => (result.value?.web_sources || []).filter((source) => source.url));
const limitations = computed(() => result.value?.limitations || []);
const nextActions = computed(() => result.value?.next_actions || []);
const visibleDemoQuestions = computed(() => (
  showAllDemoQuestions.value ? demoQuestions : demoQuestions.slice(0, 2)
));
const modeState = computed(() => {
  if (!result.value) return 'empty';
  if (result.value.retrieval_mode_requested === 'graph_web' && result.value.retrieval_mode_used === 'graph_web') {
    return 'graph_web_success';
  }
  if (result.value.retrieval_mode_requested === 'graph_web' && result.value.retrieval_mode_used === 'graph_only') {
    return 'graph_web_downgraded';
  }
  return 'graph_only';
});
const shouldShowWebSources = computed(() => (
  result.value?.retrieval_mode_used === 'graph_web' && webSources.value.length > 0
));

const assessmentPreview = computed(() => {
  if (!result.value) return [];
  return [
    ...(result.value.profit_pool || []),
    ...(result.value.control_points || []),
    ...(result.value.risk_factors || []),
  ].slice(0, 8);
});

const topCandidate = computed(() => candidateSegments.value[0]);
const humanSummary = computed(() => {
  const target = result.value?.recommendation?.target_name || '当前推荐环节';
  const candidate = topCandidate.value;
  if (!candidate) {
    return result.value?.decision_summary || result.value?.answer || '当前图谱数据不足，无法形成稳定推荐。';
  }
  const capability = dimensionLevel(candidate, 'capability_fit');
  const evidence = dimensionLevel(candidate, 'evidence_completeness');
  const upstream = dimensionLevel(candidate, 'upstream_dependency_risk');
  const unknowns = Object.entries(candidate.dimension_scores || {})
    .filter(([, detail]) => detail?.level === 'unknown' || detail?.score === null)
    .map(([key]) => dimensionLabels[key] || key);
  const missingText = unknowns.length
    ? `当前图谱对${unknowns.join('、')}的数据仍不充分。`
    : '当前图谱关键维度已有可追溯证据。';
  return `${target}与企业现有能力的匹配度为${capability}，证据完整度为${evidence}，上游依赖风险为${upstream}。${missingText}因此本次推荐置信度为${levelLabel(result.value?.confidence?.level)}。`;
});
const confidenceReason = computed(() => (
  (result.value?.confidence?.basis || []).map(humanizeText).join('；') || '缺少足够证据解释置信度。'
));
const humanLimitations = computed(() => limitations.value.map(humanizeText));
const reasoningSections = computed(() => {
  const candidate = topCandidate.value;
  return [
    { title: '企业能力', text: candidate ? dimensionBasis(candidate, 'capability_fit') : '尚未形成候选环节。' },
    { title: '产业环节匹配', text: candidate ? `${candidate.name} 当前综合等级为 ${candidate.score}，排序依据来自图谱维度评分和可追溯证据。` : '数据不足。' },
    { title: '上游依赖', text: candidate ? dimensionBasis(candidate, 'upstream_dependency_risk') : '数据不足。' },
    { title: '控制点', text: candidate ? dimensionBasis(candidate, 'control_points') : '数据不足。' },
    { title: '利润池', text: candidate ? dimensionBasis(candidate, 'profit_pool') : '数据不足。' },
    { title: '风险', text: candidate ? dimensionBasis(candidate, 'entry_barriers') : '数据不足。' },
    { title: '最终建议', text: result.value?.recommendation?.summary ? humanizeText(result.value.recommendation.summary) : '补充证据后再复核进入策略。' },
  ];
});

const traceEntries = computed(() => {
  const trace = result.value?.trace;
  if (!trace) return [];
  return [
    { label: 'entities', value: (trace.matched_entity_ids || []).join('、') },
    { label: 'relations', value: (trace.matched_relation_ids || []).join('、') },
    { label: 'evidence', value: (trace.matched_evidence_ids || []).join('、') },
    { label: 'assessments', value: (trace.matched_assessment_ids || []).join('、') },
  ];
});

function levelLabel(level?: string) {
  return levelLabels[level || 'unknown'] || level || '数据不足';
}

function modeLabel(mode?: RetrievalMode | string) {
  return mode === 'graph_web' ? '升级模式' : '基础模式';
}

function dimensionLevel(candidate: CandidateSegment, key: string) {
  return levelLabel(candidate.dimension_scores?.[key]?.level);
}

function dimensionBasis(candidate: CandidateSegment, key: string) {
  const detail = candidate.dimension_scores?.[key];
  const label = dimensionLabels[key] || key;
  if (!detail || detail.score === null || detail.level === 'unknown') {
    return `当前图谱缺少该环节的${label} assessment，因此无法判断${label}。`;
  }
  return `${label}为${levelLabel(detail.level)}。${humanizeText(detail.basis || '')}`;
}

function humanizeText(value: string) {
  return value
    .replaceAll('capability_fit', '企业能力匹配度')
    .replaceAll('profit_pool', '利润池吸引力')
    .replaceAll('control_points', '关键控制点')
    .replaceAll('entry_barriers', '进入壁垒')
    .replaceAll('upstream_dependency_risk', '上游依赖风险')
    .replaceAll('competition_risk', '竞争风险')
    .replaceAll('evidence_completeness', '证据完整度')
    .replaceAll('unknown', '数据不足')
    .replaceAll('high', '高')
    .replaceAll('medium', '中')
    .replaceAll('low', '低')
    .replaceAll('graph_web', '升级模式')
    .replaceAll('graph_only', '基础模式');
}

function formatAccessedAt(value?: string) {
  if (!value) return '未知';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString('zh-CN', { hour12: false });
}

function applyQuestion(value: string) {
  question.value = value;
}

async function submit() {
  const value = question.value.trim();
  if (!value) return;
  activeController?.abort();
  const requestId = activeRequestId.value + 1;
  activeRequestId.value = requestId;
  const controller = new AbortController();
  activeController = controller;
  loading.value = true;
  error.value = '';
  try {
    const response = await runDecisionAnalysis({
      question: value,
      scenario: 'market_entry',
      retrieval_mode: retrievalMode.value,
      constraints: {
        company_capabilities: capabilities.value,
        budget_level: budgetLevel.value,
        risk_preference: riskPreference.value,
        time_horizon: timeHorizon.value,
      },
    }, controller.signal);
    if (requestId === activeRequestId.value) {
      result.value = response;
    }
  } catch (caught) {
    if (controller.signal.aborted) return;
    if (requestId === activeRequestId.value) {
      error.value = caught instanceof Error ? caught.message : '决策分析请求失败';
    }
  } finally {
    if (requestId === activeRequestId.value) {
      loading.value = false;
      activeController = null;
    }
  }
}
</script>
