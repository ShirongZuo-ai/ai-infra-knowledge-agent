<template>
  <section class="tree-panel">
    <div class="panel-title">
      <div>
        <span class="eyebrow">产业拆解</span>
        <h2>产业链拆解树</h2>
      </div>
      <div class="tree-panel__legend">
        <span><i class="dot dot--blue" /> 产品/服务</span>
        <span><i class="dot dot--amber" /> 企业主体</span>
        <span>点击环节展开下钻，点击实体看画像</span>
      </div>
    </div>

    <div ref="chartRef" class="tree-chart" />
  </section>
</template>

<script setup lang="ts">
import * as echarts from 'echarts';
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue';

import type { GraphNode, TaxonomyGroup, TaxonomyLeaf } from '@/types/graph';

const props = defineProps<{
  taxonomy: TaxonomyGroup[];
  active: boolean;
}>();

const emit = defineEmits<{
  selectNode: [nodeId: string];
}>();

const chartRef = ref<HTMLDivElement>();
let chart: echarts.ECharts | null = null;

const LAYER_COLORS: Record<string, string> = {
  上游基础层: '#2563eb',
  中游设施层: '#059669',
  下游服务层: '#d97706',
  支撑生态层: '#7c3aed',
};

// 叶子实体按类型着色:企业琥珀、产品/服务天蓝。
function leafColor(node: GraphNode) {
  return node.type === 'Company' ? '#d97706' : '#0ea5e9';
}

interface TreeNode {
  name: string;
  nodeId?: string;
  label?: Record<string, unknown>;
  itemStyle?: Record<string, unknown>;
  lineStyle?: Record<string, unknown>;
  tooltip?: Record<string, unknown>;
  collapsed?: boolean;
  children?: TreeNode[];
}

function entityNode(node: GraphNode): TreeNode {
  return {
    name: node.name,
    nodeId: node.id,
    itemStyle: { color: leafColor(node) },
    label: { fontSize: 12 },
    tooltip: {
      formatter: `<strong>${node.name}</strong>（${node.type === 'Company' ? '企业' : '产品/服务'}）<br/>${
        node.summary || node.description || ''
      }`,
    },
  };
}

// L3 叶子:产品为节点,生产它的企业挂在产品下(层级 L3→产品→企业)。
function leafNode(leaf: TaxonomyLeaf): TreeNode {
  const base = entityNode(leaf.node);
  if (leaf.companies.length) {
    base.children = leaf.companies.map(entityNode);
  }
  return base;
}

// 把一个分组(层/L1/L2/L3)递归转成 ECharts 树节点。
function groupNode(group: TaxonomyGroup, color: string): TreeNode {
  const children: TreeNode[] = [
    ...group.children.map((child) => groupNode(child, color)),
    ...group.leaves.map(leafNode),
  ];
  const isLeafGroup = group.level === 'l3';
  return {
    name: `${group.name} (${group.nodeCount})`,
    itemStyle: { color: isLeafGroup ? '#94a3b8' : color },
    lineStyle: { color: '#cbd5e1' },
    label: {
      fontSize: group.level === 'l1' ? 13 : 12,
      fontWeight: group.level === 'l1' ? 650 : 400,
      color: group.level === 'l3' ? '#475569' : '#1e293b',
    },
    children,
  };
}

function buildTree(): TreeNode {
  return {
    name: 'AI 基建产业链',
    label: { fontSize: 15, fontWeight: 700 },
    children: props.taxonomy.map((layer) => {
      const color = LAYER_COLORS[layer.name] || '#475569';
      return {
        name: `${layer.name} (${layer.nodeCount})`,
        itemStyle: { color },
        lineStyle: { color },
        label: { fontSize: 14, fontWeight: 650, color },
        children: layer.children.map((l1) => groupNode(l1, color)),
      };
    }),
  };
}

function renderChart() {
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
  }

  chart.setOption(
    {
      tooltip: { trigger: 'item', triggerOn: 'mousemove', confine: true },
      series: [
        {
          type: 'tree',
          data: [buildTree()],
          left: 110,
          right: 200,
          top: 8,
          bottom: 8,
          symbol: 'circle',
          symbolSize: 8,
          expandAndCollapse: true,
          // 默认展开到 L2(root→层→L1→L2),L3 和实体收起,点了再下钻,避免一次铺满 468 个。
          initialTreeDepth: 3,
          roam: true,
          label: { position: 'left', verticalAlign: 'middle', align: 'right', fontSize: 12, color: '#0f172a' },
          leaves: { label: { position: 'right', verticalAlign: 'middle', align: 'left' } },
          emphasis: { focus: 'descendant' },
          animationDuration: 350,
          animationDurationUpdate: 450,
        },
      ],
    },
    true,
  );
}

watch(
  () => [props.active, props.taxonomy] as const,
  async () => {
    await nextTick();
    renderChart();
    chart?.resize();
  },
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
