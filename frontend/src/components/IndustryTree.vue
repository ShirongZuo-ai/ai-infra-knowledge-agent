<template>
  <section class="tree-panel">
    <div class="panel-title">
      <div>
        <span class="eyebrow">产业拆解</span>
        <h2>层级 → 环节 → 技术 → 产品 → 公司</h2>
      </div>
      <div class="tree-panel__legend">
        <span class="value-badge level--high">利润池·高</span>
        <span>有连线的产品挂在技术下，「← 公司」为提供方；点击环节/大类展开收起，点实体看画像</span>
      </div>
    </div>

    <div ref="chartRef" class="tree-chart" />
  </section>
</template>

<script setup lang="ts">
import * as echarts from 'echarts';
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue';

import type { AssessmentItem, LayerGroup, MapEntity, SegmentGroup } from '@/types/graph';
import { topAssessments } from '@/utils/graph';

const props = defineProps<{
  layerGroups: LayerGroup[];
  active: boolean;
  // 当前选中实体所在的环节名：树默认展开这个环节，打开页面即可看到完整拆解路径。
  selectedSegment?: string;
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

function entityLeaf(node: MapEntity, color: string): TreeNode {
  return {
    name: node.name,
    nodeId: node.id,
    label: { fontSize: 12 },
    itemStyle: { color },
    tooltip: { formatter: entityTooltip(node) },
  };
}

// 环节内按真实关系构建「技术 → 产品 → 公司」链：
// 有连线的产品挂到对应技术下、公司挂到对应产品下；没连线的落到保底分组，保证一个不丢。
function buildSegmentChain(segment: SegmentGroup): TreeNode[] {
  const bucketOf = (type: string) =>
    segment.typeGroups.find((item) => item.type === type)?.nodes ?? [];
  const techs = bucketOf('Technology');
  const products = [...bucketOf('ProductService'), ...bucketOf('Product')];
  const companies = bucketOf('Company');
  const productById = new Map(products.map((node) => [node.id, node]));
  const companyById = new Map(companies.map((node) => [node.id, node]));

  const counterpartIds = (node: MapEntity) => node.relationSummary.map((item) => item.counterpartId);

  // 公司不再单独占一级（会造成标签漂移互相压字），改为内联标注在产品叶子上：
  // 「NVIDIA H100 GPU ← NVIDIA」。有连线的公司从「公司主体」保底组中剔除避免重复。
  const usedCompanies = new Set<string>();
  const usedProducts = new Set<string>();

  const productNode = (product: MapEntity): TreeNode => {
    const companyIds = counterpartIds(product).filter((id) => companyById.has(id));
    companyIds.forEach((id) => usedCompanies.add(id));
    const names = companyIds.map((id) => companyById.get(id)!.name);
    const leaf = entityLeaf(product, '#0ea5e9');
    return names.length ? { ...leaf, name: `${product.name} ← ${names.join('、')}` } : leaf;
  };

  const techNodes: TreeNode[] = techs.map((tech) => {
    const linkedProducts = counterpartIds(tech)
      .filter((id) => productById.has(id) && !usedProducts.has(id))
      .map((id) => {
        usedProducts.add(id);
        return productNode(productById.get(id)!);
      });
    const leaf = entityLeaf(tech, '#7c3aed');
    return linkedProducts.length ? { ...leaf, children: linkedProducts } : leaf;
  });

  const restProducts = products.filter((node) => !usedProducts.has(node.id)).map(productNode);
  const restCompanies = companies
    .filter((node) => !usedCompanies.has(node.id))
    .map((node) => entityLeaf(node, '#d97706'));

  const groups: TreeNode[] = [];
  if (techNodes.length) {
    groups.push({
      name: `关键技术 (${techs.length})`,
      label: { fontSize: 12, color: '#475569' },
      itemStyle: { color: '#94a3b8' },
      collapsed: false,
      children: techNodes,
    });
  }
  if (restProducts.length) {
    groups.push({
      name: `产品/服务 (${restProducts.length})`,
      label: { fontSize: 12, color: '#475569' },
      itemStyle: { color: '#94a3b8' },
      collapsed: false,
      children: restProducts,
    });
  }
  if (restCompanies.length) {
    groups.push({
      name: `公司主体 (${restCompanies.length})`,
      label: { fontSize: 12, color: '#475569' },
      itemStyle: { color: '#94a3b8' },
      collapsed: false,
      children: restCompanies,
    });
  }
  return groups;
}

// expandSegment：展开这个环节的拆解链，其余收起（点击环节可继续展开）。
function buildTree(expandSegment?: string): TreeNode {
  return {
    name: 'AI 基建产业链',
    label: { fontSize: 15, fontWeight: 700 },
    children: props.layerGroups.map((group) => {
      const color = LAYER_COLORS[group.layer] || '#475569';
      const containsExpanded = group.segments.some((segment) => segment.name === expandSegment);

      const segmentNode = (segment: SegmentGroup): TreeNode => ({
        name: segment.name,
        nodeId: segment.segmentNodeId,
        // 展开某环节时，兄弟环节只显示名字不带价值徽章——宽徽章会和链条叶子标签打架。
        label:
          !expandSegment || segment.name === expandSegment
            ? segmentLabel(segment.name, segment.assessments)
            : { fontSize: 13, fontWeight: 650, color: '#0f172a' },
        itemStyle: { color, borderColor: color },
        lineStyle: { color: '#cbd5e1' },
        collapsed: segment.name !== expandSegment,
        children: buildSegmentChain(segment),
      });

      return {
        name: group.layer,
        label: { fontSize: 14, fontWeight: 650, color },
        itemStyle: { color },
        lineStyle: { color },
        // 展开某环节时收起其它层级，把纵向空间让给拆解链，避免标签互相压字。
        collapsed: expandSegment ? !containsExpanded : false,
        // 层与环节之间插入产业大类；未分组的层（支撑生态层）环节直接平铺。
        children: group.categories.flatMap((category) => {
          if (!category.name) {
            return category.segments.map(segmentNode);
          }
          const containsExpandedSegment = category.segments.some(
            (segment) => segment.name === expandSegment,
          );
          return [
            {
              name: category.name,
              label: { fontSize: 13, fontWeight: 600, color: '#334155' },
              itemStyle: { color: '#64748b' },
              lineStyle: { color },
              collapsed: expandSegment ? !containsExpandedSegment : false,
              children: category.segments.map(segmentNode),
            },
          ];
        }),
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

  chart.setOption(buildOption(expandSegment ?? props.selectedSegment), true);
}

watch(
  () => [props.active, props.layerGroups, props.selectedSegment] as const,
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
