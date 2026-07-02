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
let focusTimer: number | undefined;
let renderTimer: number | undefined;
let centerAnimationFrame: number | undefined;
let currentCenter: [number, number] | null = null;

function renderChart() {
  if (!props.active || !chartRef.value) {
    return;
  }

  if (!hasChartSize()) {
    scheduleRenderChart();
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
      symbolSize: 42,
      itemStyle: {
        borderColor: '#ffffff',
        borderWidth: 2,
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

    return {
      source: edge.source,
      target: edge.target,
      value: formatEdgeType(edge.type, edge.name),
      lineStyle: {
        width: 1.4,
        opacity: 0.48,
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

  chart.setOption(
    {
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
            itemStyle: {
              borderColor: '#f59e0b',
              borderWidth: 4,
            },
            lineStyle: {
              width: 3,
              opacity: 0.95,
            },
          },
        },
      ],
    },
  );
  chart.resize();
  scheduleFocusSelectedNode();
}

function resizeChart() {
  if (!props.active || !hasChartSize()) {
    return;
  }
  chart?.resize();
  scheduleFocusSelectedNode();
}

function scheduleRenderChart() {
  window.clearTimeout(renderTimer);
  renderTimer = window.setTimeout(() => {
    renderChart();
  }, 80);
}

function scheduleFocusSelectedNode() {
  window.clearTimeout(focusTimer);
  focusTimer = window.setTimeout(() => {
    focusSelectedNode();
  }, 0);
}

function focusSelectedNode() {
  if (!chart || !props.active || !props.selectedNodeId) {
    return;
  }

  const dataIndex = props.graph.nodes.findIndex((node) => node.id === props.selectedNodeId);
  if (dataIndex < 0) {
    return;
  }

  chart.dispatchAction({
    type: 'downplay',
    seriesIndex: 0,
  });
  chart.dispatchAction({
    type: 'highlight',
    seriesIndex: 0,
    dataIndex,
  });
  chart.dispatchAction({
    type: 'focusNodeAdjacency',
    seriesIndex: 0,
    dataIndex,
  });

  if (props.active) {
    centerSelectedNode(dataIndex);
    chart.dispatchAction({
      type: 'showTip',
      seriesIndex: 0,
      dataIndex,
    });
  }
}

function easeOutCubic(t: number) {
  return 1 - Math.pow(1 - t, 3);
}

function getGraphCentroid(): [number, number] {
  const seriesModel = chart?.getModel().getSeriesByIndex(0);
  const data = seriesModel?.getData();
  const count = data?.count() ?? 0;
  let sumX = 0;
  let sumY = 0;
  let valid = 0;

  for (let i = 0; i < count; i += 1) {
    const layout = data?.getItemLayout(i) as [number, number] | undefined;
    if (layout && Number.isFinite(layout[0]) && Number.isFinite(layout[1])) {
      sumX += layout[0];
      sumY += layout[1];
      valid += 1;
    }
  }

  return valid > 0 ? [sumX / valid, sumY / valid] : [0, 0];
}

function animateCenterTo(target: [number, number], duration = 420) {
  if (!chart) {
    return;
  }

  if (centerAnimationFrame !== undefined) {
    cancelAnimationFrame(centerAnimationFrame);
    centerAnimationFrame = undefined;
  }

  const from = currentCenter ?? getGraphCentroid();
  const startTime = performance.now();

  const step = (now: number) => {
    if (!chart) {
      centerAnimationFrame = undefined;
      return;
    }

    const t = Math.min((now - startTime) / duration, 1);
    const eased = easeOutCubic(t);
    const x = from[0] + (target[0] - from[0]) * eased;
    const y = from[1] + (target[1] - from[1]) * eased;

    chart.setOption({
      series: [{ center: [x, y] }],
    });

    if (t < 1) {
      centerAnimationFrame = requestAnimationFrame(step);
    } else {
      currentCenter = target;
      centerAnimationFrame = undefined;
    }
  };

  centerAnimationFrame = requestAnimationFrame(step);
}

function centerSelectedNode(dataIndex: number) {
  if (!chart || !hasChartSize()) {
    return;
  }

  const seriesModel = chart.getModel().getSeriesByIndex(0);
  const data = seriesModel?.getData();
  const layout = data?.getItemLayout(dataIndex) as [number, number] | undefined;

  if (!layout || !Number.isFinite(layout[0]) || !Number.isFinite(layout[1])) {
    return;
  }

  animateCenterTo(layout);
}

function hasChartSize() {
  const element = chartRef.value;
  return Boolean(element && element.clientWidth > 0 && element.clientHeight > 0);
}

onMounted(() => {
  if (props.active) {
    nextTick(renderChart);
  }
  window.addEventListener('resize', resizeChart);
});

onBeforeUnmount(() => {
  window.clearTimeout(focusTimer);
  window.clearTimeout(renderTimer);
  if (centerAnimationFrame !== undefined) {
    cancelAnimationFrame(centerAnimationFrame);
  }
  window.removeEventListener('resize', resizeChart);
  chart?.dispose();
  chart = null;
});

watch(
  () => [props.graph.nodes, props.graph.edges],
  () => {
    currentCenter = null;
    if (props.active) {
      nextTick(renderChart);
    }
  },
  { deep: true },
);

watch(
  () => props.selectedNodeId,
  () => {
    scheduleFocusSelectedNode();
  },
);

watch(
  () => props.active,
  (active) => {
    if (active) {
      nextTick(() => {
        renderChart();
        scheduleFocusSelectedNode();
      });
    }
  },
);
</script>