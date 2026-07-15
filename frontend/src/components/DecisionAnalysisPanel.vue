<template>
  <section class="decision-panel">
    <div class="decision-form">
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
        :rows="3"
        resize="none"
        placeholder="输入企业进入 AI 基建产业链的决策问题"
      />

      <div class="demo-questions">
        <el-button
          v-for="item in demoQuestions"
          :key="item"
          text
          size="small"
          @click="applyQuestion(item)"
        >
          {{ item }}
        </el-button>
      </div>

      <div class="constraint-grid">
        <el-select v-model="capabilities" multiple collapse-tags collapse-tags-tooltip placeholder="企业能力">
          <el-option label="软件开发" value="软件开发" />
          <el-option label="系统集成" value="系统集成" />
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
        <el-alert
          v-if="isDowngraded"
          type="warning"
          show-icon
          :closable="false"
          title="外部检索未成功，本次已自动使用纯图谱模式完成分析。"
        />
      </div>

      <el-alert v-if="error" type="error" show-icon :closable="false" :title="error" />
    </div>

    <div v-if="result" class="decision-result">
      <section class="decision-summary">
        <div>
          <span class="eyebrow">核心建议</span>
          <h3>{{ result.recommendation?.target_name || '数据不足' }}</h3>
          <p>{{ result.decision_summary || result.answer }}</p>
        </div>
        <el-tag :type="confidenceType" size="large">
          {{ result.confidence?.level || 'low' }} · {{ Math.round((result.confidence?.score || 0) * 100) }}%
        </el-tag>
      </section>

      <section class="decision-mode-result">
        <el-tag effect="plain">请求模式：{{ result.retrieval_mode_requested }}</el-tag>
        <el-tag :type="result.retrieval_mode_used === 'graph_web' ? 'success' : 'info'" effect="plain">
          实际模式：{{ result.retrieval_mode_used }}
        </el-tag>
      </section>

      <section class="reason-chain">
        <span>企业能力</span>
        <span>匹配产业环节</span>
        <span>上游依赖</span>
        <span>控制点</span>
        <span>利润池</span>
        <span>风险</span>
        <span>建议</span>
      </section>

      <el-table :data="candidateSegments" class="candidate-table" size="small">
        <el-table-column prop="name" label="候选环节" min-width="150" />
        <el-table-column prop="score" label="等级" width="80" />
        <el-table-column label="能力匹配" width="100">
          <template #default="{ row }">{{ row.dimension_scores?.capability_fit?.level || 'unknown' }}</template>
        </el-table-column>
        <el-table-column label="利润池" width="90">
          <template #default="{ row }">{{ row.dimension_scores?.profit_pool?.level || 'unknown' }}</template>
        </el-table-column>
        <el-table-column label="控制点" width="90">
          <template #default="{ row }">{{ row.dimension_scores?.control_points?.level || 'unknown' }}</template>
        </el-table-column>
        <el-table-column label="证据" width="80">
          <template #default="{ row }">{{ row.evidence_ids?.length || 0 }}</template>
        </el-table-column>
        <el-table-column label="优势 / 风险" min-width="210">
          <template #default="{ row }">
            <div class="compact-list">
              <span>优势：{{ row.strengths?.join('、') || '数据不足' }}</span>
              <span>风险：{{ row.risks?.join('、') || '未形成强风险判断' }}</span>
            </div>
          </template>
        </el-table-column>
      </el-table>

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
              <strong>{{ item.id }}</strong> {{ item.type }} · {{ item.value_level }}
            </li>
          </ul>
        </div>
      </section>

      <section v-if="webSources.length" class="web-sources">
        <h4>外部来源</h4>
        <a
          v-for="source in webSources"
          :key="source.url || source.title"
          :href="source.url"
          target="_blank"
          rel="noreferrer"
        >
          <strong>{{ source.title || source.domain || '外部来源' }}</strong>
          <span>{{ [source.domain, source.snippet].filter(Boolean).join(' · ') }}</span>
        </a>
      </section>

      <section class="limitations">
        <h4>局限性与下一步</h4>
        <p v-for="item in limitations" :key="item">{{ item }}</p>
        <p v-for="item in nextActions" :key="item">{{ item }}</p>
      </section>

      <section class="trace-panel">
        <h4>Trace</h4>
        <p v-for="item in traceEntries" :key="item.label">
          <strong>{{ item.label }}</strong> {{ item.value || '无' }}
        </p>
      </section>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';

import { runDecisionAnalysis } from '@/api/graph';
import type { DecisionPayload, RetrievalMode } from '@/types/graph';

const demoQuestions = [
  '一家具有软件开发和系统集成能力、预算中等的企业，准备进入 AI 基建产业链，应该优先进入哪个环节？',
  '为什么一家资金有限的新进入者不适合直接进入 GPU 芯片环节？',
  '如果企业选择进入 AI 服务器环节，需要具备哪些能力和上游资源？',
  'AI 基建产业链中，哪些控制点最影响新进入者的成功率？',
  '从利润池、进入壁垒和供应链风险看，哪些细分环节更适合新进入者？',
  '仅根据当前图谱，我们还缺少哪些信息才能做出更可靠的进入决策？',
];

const retrievalOptions = [
  { label: '基础模式：仅产业图谱', value: 'graph_only' },
  { label: '升级模式：图谱 + 互联网', value: 'graph_web' },
];

const question = ref(demoQuestions[0]);
const retrievalMode = ref<RetrievalMode>('graph_only');
const capabilities = ref<string[]>(['软件开发', '系统集成']);
const budgetLevel = ref('medium');
const riskPreference = ref('balanced');
const timeHorizon = ref('medium');
const loading = ref(false);
const error = ref('');
const result = ref<DecisionPayload | null>(null);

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
const isDowngraded = computed(() => (
  !!result.value && result.value.retrieval_mode_requested !== result.value.retrieval_mode_used
));

const assessmentPreview = computed(() => {
  if (!result.value) return [];
  return [
    ...(result.value.profit_pool || []),
    ...(result.value.control_points || []),
    ...(result.value.risk_factors || []),
  ].slice(0, 8);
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

function applyQuestion(value: string) {
  question.value = value;
}

async function submit() {
  const value = question.value.trim();
  if (!value) return;
  loading.value = true;
  error.value = '';
  try {
    result.value = await runDecisionAnalysis({
      question: value,
      scenario: 'market_entry',
      retrieval_mode: retrievalMode.value,
      constraints: {
        company_capabilities: capabilities.value,
        budget_level: budgetLevel.value,
        risk_preference: riskPreference.value,
        time_horizon: timeHorizon.value,
      },
    });
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : '决策分析请求失败';
  } finally {
    loading.value = false;
  }
}
</script>
