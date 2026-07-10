<template>
  <section class="tree-panel">
    <div class="panel-title">
      <div>
        <span class="eyebrow">产业拆解</span>
        <h2>层级 → 环节 → 技术 → 产品 → 公司</h2>
      </div>
      <div class="tree-panel__legend">
        <span class="value-badge level--high">利润池·高</span>
        <span>点击环节/分组可展开收起，点击实体查看画像</span>
      </div>
    </div>

    <div ref="chartRef" class="tree-chart" />
  </section>
</template>

<script setup lang="ts">
import * as echarts from 'echarts';
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue';

import type { AssessmentItem, LayerGroup, MapEntity } from '@/types/graph';
import { topAssessments } from '@/utils/graph';

const props = defineProps<{
  layerGroups: LayerGroup[];
  active: boolean;
}>();

const emit = defineEmits<{
  selectNode: [nodeId: string];
}>();

const chartRef = ref<HTMLDivElement>();
let chart: echarts.ECharts | null = null;

// 树状拆解的分组顺序：按任务要求 关键技术 → 产品/服务 → 公司主体。
const TYPE_GROUP_ORDER: Array<{ type: string; label: string }> = [
  { type: 'Technology', label: '关键技术' },
  { type: 'ProductService', label: '产品/服务' },
  { type: 'Company', label: '公司主体' },
];

const LAYER_COLORS: Record<string, string> = {
  上游基础层: '#2563eb',
  中游设施层: '#059669',
  下游服务层: '#d97706',
  支撑生态层: '#7c3aed',
};

const LEVEL_COLORS: Record<string, string> = {
  high: '#1d4ed8',
  mid: '#b45309',
  low: '#64748b',
};

interface TreeNode {
  name: string;
  nodeId?: string;
  value?: string;
  label?: Record<string, unknown>;
  itemStyle?: Record<string, unknown>;
  lineStyle?: Record<string, unknown>;
  tooltip?: Record<string, unknown>;
  collapsed?: boolean;
  children?: TreeNode[];
}

function levelKey(level: string) {
  if (['高', '强'].some((k) => level?.includes(k))) {
    return 'high';
  }
  if (['低', '弱'].some((k) => level?.includes(k))) {
    return 'low';
  }
  return 'mid';
}

// 环节名后追加价值标记（富文本片段），例如「AI芯片/GPU  利润池·高」。
function segmentLabel(name: string, assessments: AssessmentItem[] | undefined) {
  const badges = topAssessments(assessments, 2);
  if (!badges.length) {
    return { formatter: name };
  }
  const parts = badges.map((item, index) => `{lv_${levelKey(item.value_level)}|${item.type}·${item.value_level || '待评'}}`);
  return {
    formatter: [`{seg|${name}}`, ...parts].join(' '),
    rich: {
      seg: { fontSize: 13, fontWeight: 650, color: '#0f172a' },
      lv_high: {
        fontSize: 10,
        color: '#fff',
        backgroundColor: LEVEL_COLORS.high,
        borderRadius: 8,
        padding: [2, 6, 1, 6],
      },
      lv_mid: {
        fontSize: 10,
        color: '#fff',
        backgroundColor: LEVEL_COLORS.mid,
        borderRadius: 8,
        padding: [2, 6, 1, 6],
      },
      lv_low: {
        fontSize: 10,
        color: '#fff',
        backgroundColor: LEVEL_COLORS.low,
        borderRadius: 8,
        padding: [2, 6, 1, 6],
      },
    },
  };
}

function entityTooltip(node: MapEntity) {
  const badges = topAssessments(node.assessments, 4)
    .map((item) => `${item.type}（${item.value_level}）：${item.summary}`)
    .join('<br/>');
  const summary = node.summary || node.description || '';
  return `<strong>${node.name}</strong><br/>${summary}${badges ? `<br/><br/>${badges}` : ''}`;
}

// expandSegment：只展开这个环节的实体明细，其余收起（默认全部收起，点击按需展开）。
function buildTree(expandSegment?: string): TreeNode {
  return {
    name: 'AI 基建产业链',
    label: { fontSize: 15, fontWeight: 700 },
    children: props.layerGroups.map((group) => {
      const color = LAYER_COLORS[group.layer] || '#475569';
      return {
        name: group.layer,
        label: { fontSize: 14, fontWeight: 650, color },
        itemStyle: { color },
        lineStyle: { color },
        children: group.segments.map((segment) => ({
          name: segment.name,
          nodeId: segment.segmentNodeId,
          label: segmentLabel(segment.name, segment.assessments),
          itemStyle: { color, borderColor: color },
          lineStyle: { color: '#cbd5e1' },
          collapsed: segment.name !== expandSegment,
          children: TYPE_GROUP_ORDER.flatMap(({ type, label }) => {
            const bucket = segment.typeGroups.find((item) => item.type === type);
            if (!bucket?.nodes.length) {
              return [];
            }
            return [
              {
                name: `${label} (${bucket.nodes.length})`,
                label: { fontSize: 12, color: '#475569' },
                itemStyle: { color: '#94a3b8' },
                collapsed: false,
                children: bucket.nodes.map((node) => ({
                  name: node.name,
                  nodeId: node.id,
                  label: { fontSize: 12 },
                  itemStyle: { color: '#0ea5e9' },
                  tooltip: { formatter: entityTooltip(node) },
                })),
              },
            ];
          }),
        })),
      };
    }),
  };
}

function buildOption(expandSegment?: string) {
  return {
    tooltip: { trigger: 'item', triggerOn: 'mousemove', confine: true },
    series: [
      {
        type: 'tree',
        data: [buildTree(expandSegment)],
        // 左侧留足空间给根节点标签（label 在节点左侧），否则「AI 基建产业链」会被裁掉。
        left: 110,
        right: 260,
        top: 10,
        bottom: 10,
        symbol: 'circle',
        symbolSize: 9,
        expandAndCollapse: true,
        initialTreeDepth: -1,
        roam: true,
        label: {
          position: 'left',
          verticalAlign: 'middle',
          align: 'right',
          fontSize: 13,
          color: '#0f172a',
        },
        leaves: {
          label: { position: 'right', verticalAlign: 'middle', align: 'left' },
        },
        emphasis: { focus: 'descendant' },
        animationDuration: 350,
        animationDurationUpdate: 500,
      },
    ],
  };
}

function renderChart(expandSegment?: string) {
  if (!props.active || !chartRef.value) {
    return;
  }
  if (!chart) {
    chart = echarts.init(chartRef.value);
    chart.on('click', (params) => {
      const data = params.data as TreeNode | undefined;
      if (data?.nodeId) {
        emit('selectNode', data.nodeId);
      }
    });
    if (import.meta.env.DEV) {
      // 仅开发环境：供演示/自动化测试直接展开指定环节，例如 __industryTreeFocus('AI芯片/GPU')。
      (window as unknown as Record<string, unknown>).__industryTreeFocus = (name?: string) => {
        chart?.setOption(buildOption(name), true);
      };
    }
  }

  chart.setOption(buildOption(expandSegment), true);
}

watch(
  () => [props.active, props.layerGroups] as const,
  async () => {
    await nextTick();
    renderChart();
    chart?.resize();
  },
  { deep: false },
);

onMounted(() => {
  renderChart();
  window.addEventListener('resize', handleResize);
});

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize);
  chart?.dispose();
  chart = null;
});

function handleResize() {
  chart?.resize();
}
</script>
