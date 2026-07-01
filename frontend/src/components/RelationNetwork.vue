<template>
  <section class="network-panel">
    <div class="panel-title">
      <div>
        <span class="eyebrow">关系网络</span>
        <h2>主体关系图谱</h2>
      </div>
      <el-tag effect="plain">{{ graph.nodes.length }} 节点 / {{ graph.edges.length }} 关系</el-tag>
    </div>

    <div ref="chartRef" class="network-chart" />
  </section>
</template>

<script setup lang="ts">
import * as echarts from 'echarts';
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue';

import { LAYER_ORDER } from '@/config/app';
import type { GraphPayload } from '@/types/graph';
import { formatEdgeType, formatNodeType, normalizeLayer } from '@/utils/format';

const props = defineProps<{
  graph: GraphPayload;
  selectedNodeId: string;
  active: boolean;
}>();

const emit = defineEmits<{
  selectNode: [nodeId: string];
}>();

const chartRef = ref<HTMLDivElement>();
let chart: echarts.ECharts | null = null;

function renderChart() {
  if (!chartRef.value) {
    return;
  }

  if (!chart) {
    chart = echarts.init(chartRef.value);
    chart.on('click', (params) => {
      if (params.dataType === 'node') {
        const data = params.data as { id?: string };
        if (data.id) {
          emit('selectNode', data.id);
        }
      }
    });
  }

  const categories = LAYER_ORDER.map((name) => ({ name }));
  const nodes = props.graph.nodes.map((node) => {
    const layer = normalizeLayer(node.layer);
    return {
      id: node.id,
      name: node.name,
      value: node.segment,
      category: Math.max(0, LAYER_ORDER.indexOf(layer)),
      symbolSize: node.id === props.selectedNodeId ? 58 : 42,
      itemStyle: {
        borderColor: node.id === props.selectedNodeId ? '#f59e0b' : '#ffffff',
        borderWidth: node.id === props.selectedNodeId ? 4 : 2,
      },
      label: {
        show: true,
        formatter: node.name,
      },
      tooltip: {
        formatter: `${node.name}<br/>${formatNodeType(node.type)} · ${node.segment || '未标注环节'}`,
      },
    };
  });

  const links = props.graph.edges.map((edge) => {
    const sourceNode = props.graph.nodes.find((node) => node.id === edge.source);
    const targetNode = props.graph.nodes.find((node) => node.id === edge.target);
    const sourceName = sourceNode?.name || edge.source;
    const targetName = targetNode?.name || edge.target;
    const isFocused = edge.source === props.selectedNodeId || edge.target === props.selectedNodeId;

    return {
      source: edge.source,
      target: edge.target,
      value: formatEdgeType(edge.type, edge.name),
      lineStyle: {
        width: isFocused ? 3 : 1.4,
        opacity: isFocused ? 0.95 : 0.42,
      },
      tooltip: {
        formatter: [
          `${sourceName} -> ${targetName}`,
          formatEdgeType(edge.type, edge.name),
          edge.summary || edge.description || '',
        ]
          .filter(Boolean)
        .join('<br/>'),
      },
    };
  });

  chart.setOption({
    animationDuration: 550,
    color: ['#2563eb', '#059669', '#d97706', '#7c3aed'],
    tooltip: {
      trigger: 'item',
      confine: true,
    },
    legend: [
      {
        top: 4,
        left: 8,
        data: categories.map((item) => item.name),
        textStyle: {
          color: '#475569',
        },
      },
    ],
    series: [
      {
        type: 'graph',
        layout: 'force',
        roam: true,
        draggable: true,
        categories,
        data: nodes,
        links,
        force: {
          repulsion: 260,
          edgeLength: [80, 160],
          gravity: 0.08,
        },
        label: {
          color: '#0f172a',
          fontSize: 12,
          width: 80,
          overflow: 'truncate',
        },
        edgeSymbol: ['none', 'arrow'],
        edgeSymbolSize: [0, 10],
        edgeLabel: {
          show: true,
          formatter: (params: { data: { value?: string } }) => params.data.value || '',
          color: '#475569',
          fontSize: 11,
          backgroundColor: 'rgba(255, 255, 255, 0.82)',
          borderRadius: 4,
          padding: [2, 4],
        },
        lineStyle: {
          color: 'source',
          curveness: 0.16,
        },
        emphasis: {
          focus: 'adjacency',
        },
      },
    ],
  });

  chart.resize();
}

function resizeChart() {
  chart?.resize();
}

onMounted(() => {
  renderChart();
  window.addEventListener('resize', resizeChart);
});

onBeforeUnmount(() => {
  window.removeEventListener('resize', resizeChart);
  chart?.dispose();
  chart = null;
});

watch(
  () => [props.graph.nodes, props.graph.edges, props.selectedNodeId],
  () => {
    nextTick(renderChart);
  },
  { deep: true },
);

watch(
  () => props.active,
  (active) => {
    if (active) {
      nextTick(renderChart);
    }
  },
);
</script>
