<template>
  <section class="network-panel">
    <div class="panel-title">
      <div>
        <span class="eyebrow">关系网络</span>
        <h2>
          {{
            reachResult
              ? `影响范围：${reachResult.center.name}`
              : pathResult
                ? `链路：${pathResult.source.name} ⇢ ${pathResult.target.name}`
                : focusTarget
                  ? `聚焦：${focusTarget.name}`
                  : '产业链主干'
          }}
        </h2>
      </div>
      <div class="network-panel__actions">
        <el-tag effect="plain" size="small">{{ viewNodeCount }} 节点 / {{ viewEdgeCount }} 连接</el-tag>

        <el-button size="small" text type="primary" @click="pathFormOpen = !pathFormOpen">查链路</el-button>
        <el-button size="small" text type="primary" @click="resetTrunk">
          {{ pathResult ? '清除链路' : reachResult || focusTarget ? '返回主干' : '收起全部' }}
        </el-button>
      </div>
    </div>

    <!-- 链路查询:选两个主体,NetworkX 找出它们之间的关系链条 -->
    <div v-if="pathFormOpen" class="path-query">
      <el-select
        v-model="pathSource"
        filterable
        placeholder="起点(企业/产品/技术)"
        size="small"
        class="path-query__select"
      >
        <el-option v-for="opt in entityOptions" :key="opt.id" :label="opt.name" :value="opt.id" />
      </el-select>
      <span class="path-query__arrow">⇢</span>
      <el-select
        v-model="pathTarget"
        filterable
        placeholder="终点"
        size="small"
        class="path-query__select"
      >
        <el-option v-for="opt in entityOptions" :key="opt.id" :label="opt.name" :value="opt.id" />
      </el-select>
      <el-button size="small" type="primary" :loading="pathLoading" @click="runPathQuery">查询</el-button>
      <span v-if="pathMessage" class="path-query__message">{{ pathMessage }}</span>
    </div>

    <div ref="chartRef" class="network-chart" />
  </section>
</template>

<script setup lang="ts">
import * as echarts from 'echarts';
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue';

import { getAnalysisPath, getAnalysisReach } from '@/api/graph';
import type { AnalysisNodeBrief, GraphNode, GraphPayload, PathsPayload, ReachItem } from '@/types/graph';
import { formatEdgeType, normalizeLayer } from '@/utils/format';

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

const LAYER_COLORS: Record<string, string> = {
  上游基础层: '#2563eb',
  中游设施层: '#059669',
  下游服务层: '#d97706',
  支撑生态层: '#7c3aed',
};

// 骨架边:构成"主干树"的结构关系(层级下钻 + 产品/企业归属)。
// PART_OF_NODE 是 HAS_SUBNODE 的反向(schema §6.1 定义,数据暂未使用,兼容处理)。
const STRUCTURAL = new Set([
  'HAS_SUBNODE',
  'PART_OF_NODE',
  'HAS_PRODUCT',
  'HAS_COMPANY',
  'PRODUCES',
  'PROVIDES_PRODUCT',
]);
const PRODUCE = new Set(['PRODUCES', 'PROVIDES_PRODUCT']);
// 可被"聚焦"的实体类型;IndustryNode 属于骨架,点它走浏览下钻。
const ENTITY_TYPES = new Set(['Company', 'ProductService', 'Technology', 'ApplicationScenario']);

// 语义关系边配色。
const SEMANTIC_COLORS: Record<string, string> = {
  COMPETES_WITH: '#dc2626',
  PARTNERS_WITH: '#16a34a',
  SUPPLIES_TO: '#2563eb',
  SERVES: '#7c3aed',
  SUPPORTS: '#0891b2',
  USES_TECHNOLOGY: '#9333ea',
  CONSTRAINS: '#ea580c',
  AFFECTED_BY: '#64748b',
};

const LAYER_PREFIX = '__layer__';
const layerId = (layer: string) => `${LAYER_PREFIX}${layer}`;
const isLayer = (id: string) => id.startsWith(LAYER_PREFIX);

// 布局常量:列按 上游→中游→下游→支撑 从左到右;展开的子级向右下伸展。
const COLUMN_GAP = 2000; // 相邻层级列的水平间距(容纳最深 4 级展开 + 标签,互不侵入)
const LEVEL_DX = 420; // 每深一级向右的偏移(要躲开父级标签的横向延伸)
const L1_DY = 220; // 主干环节的行距
const CHILD_DY = 110; // 展开子级的行距
// 语义缩放:每世界单位的像素数达到该值才显示子级标签(拉远只留圆点,防止文字压到别的节点)。
// 推导:标签约 190px,子级横向偏移 420 世界单位,190/420≈0.45,取 0.5 留余量。
const DEEP_LABEL_PPW = 0.5;
const HEADER_Y = -320; // 列标题高度
// 世界边界:两个隐形锚点撑住坐标系,保证 zoom=1 的基准比例永远一致。
const WORLD = { x0: -350, y0: -500, x1: 8200, y1: 3200 };
// 聚焦模式的同心环半径(要装得下左右两侧的标签文字)。
const RING_STEP = 300;

// ===== 从真实骨架边构建"主干树":层级 → L1 → L2 → L3 → 产品 → 企业 =====
const backbone = computed(() => {
  const byId = new Map(props.graph.nodes.map((node) => [node.id, node]));
  const children = new Map<string, string[]>();
  const parent = new Map<string, string>();

  const addChild = (p: string, c: string) => {
    if (!children.has(p)) {
      children.set(p, []);
    }
    if (!children.get(p)!.includes(c)) {
      children.get(p)!.push(c);
    }
    if (!parent.has(c)) {
      parent.set(c, p);
    }
  };

  const producedBy = new Map<string, string>();
  for (const edge of props.graph.edges) {
    if (!PRODUCE.has(edge.type)) {
      continue;
    }
    const source = byId.get(edge.source);
    const target = byId.get(edge.target);
    if (source?.type === 'Company' && target?.type === 'ProductService' && !producedBy.has(source.id)) {
      producedBy.set(source.id, target.id);
    }
  }

  for (const edge of props.graph.edges) {
    const source = byId.get(edge.source);
    const target = byId.get(edge.target);
    if (!source || !target) {
      continue;
    }
    if (edge.type === 'HAS_SUBNODE' || edge.type === 'HAS_PRODUCT') {
      addChild(source.id, target.id);
    } else if (edge.type === 'PART_OF_NODE') {
      addChild(target.id, source.id); // 反向的 HAS_SUBNODE
    } else if (edge.type === 'HAS_COMPANY') {
      const product = producedBy.get(target.id);
      addChild(product ?? source.id, target.id);
    }
  }

  const subnodeTargets = new Set(
    props.graph.edges.filter((edge) => edge.type === 'HAS_SUBNODE').map((edge) => edge.target),
  );
  const layerNames: string[] = [];
  for (const node of props.graph.nodes) {
    if (node.type !== 'IndustryNode' || subnodeTargets.has(node.id)) {
      continue;
    }
    const layer = normalizeLayer(node.layer) || '未标注层级';
    if (!layerNames.includes(layer)) {
      layerNames.push(layer);
    }
    addChild(layerId(layer), node.id);
  }
  const order = Object.keys(LAYER_COLORS);
  layerNames.sort((a, b) => {
    const ra = order.indexOf(a);
    const rb = order.indexOf(b);
    return (ra === -1 ? 99 : ra) - (rb === -1 ? 99 : rb);
  });

  return { byId, children, parent, layerIds: layerNames.map(layerId) };
});

// ===== 每个节点的"永久家坐标":只由树结构决定,一次算完,永不改变 =====
const homes = computed(() => {
  const { children, layerIds } = backbone.value;
  const pos = new Map<string, { x: number; y: number }>();

  const placeSubtree = (id: string, x: number, y: number) => {
    const cs = children.get(id) || [];
    cs.forEach((c, i) => {
      const cx = x + LEVEL_DX;
      // 子级从父节点"下一行"开始,避免第一个子节点压住父节点的标签。
      const cy = y + (i + 1) * CHILD_DY;
      pos.set(c, { x: cx, y: cy });
      placeSubtree(c, cx, cy);
    });
  };

  layerIds.forEach((lid, idx) => {
    const baseX = idx * COLUMN_GAP;
    pos.set(lid, { x: baseX, y: HEADER_Y });
    (children.get(lid) || []).forEach((l1, i) => {
      const y = i * L1_DY;
      pos.set(l1, { x: baseX, y });
      placeSubtree(l1, baseX, y);
    });
  });
  return pos;
});

// 每个节点归属的 L1 主干环节(用于把实体间关系聚合到环节层面)。
const l1EdgeSummary = computed(() => {
  const { parent } = backbone.value;
  const cache = new Map<string, string | null>();
  const l1Of = (id: string): string | null => {
    if (cache.has(id)) {
      return cache.get(id)!;
    }
    const path: string[] = [];
    let cur: string | undefined = id;
    let result: string | null = null;
    while (cur && !isLayer(cur)) {
      path.push(cur);
      const p: string | undefined = parent.get(cur);
      if (p && isLayer(p)) {
        result = cur;
        break;
      }
      cur = p;
    }
    for (const n of path) {
      cache.set(n, result);
    }
    return result;
  };

  const counts = new Map<string, number>();
  for (const edge of props.graph.edges) {
    if (STRUCTURAL.has(edge.type)) {
      continue;
    }
    const a = l1Of(edge.source);
    const b = l1Of(edge.target);
    if (!a || !b || a === b) {
      continue;
    }
    const key = `${a}>${b}`;
    counts.set(key, (counts.get(key) || 0) + 1);
  }
  return [...counts.entries()]
    .sort((x, y) => y[1] - x[1])
    .slice(0, 30)
    .map(([key, count]) => {
      const [source, target] = key.split('>');
      return { source, target, count };
    });
});

// 浏览模式:已展开的骨架节点集合(手风琴,任意时刻只开一条路径)。
const expandedIds = ref<Set<string>>(new Set());
const forceExplore = ref(false);
let internalSelect = false;

// ===== NetworkX 链路查询 / 关键枢纽 =====
const pathFormOpen = ref(false);
const pathSource = ref('');
const pathTarget = ref('');
const pathLoading = ref(false);
const pathMessage = ref('');
const pathResult = ref<PathsPayload | null>(null);

// 链路查询候选:全部业务实体(按类型再按名称排序,搜索框可过滤)。
const entityOptions = computed(() =>
  props.graph.nodes
    .filter((node) => ENTITY_TYPES.has(node.type))
    .sort((a, b) => a.type.localeCompare(b.type) || a.name.localeCompare(b.name, 'zh-CN')),
);

async function runPathQuery() {
  if (!pathSource.value || !pathTarget.value) {
    pathMessage.value = '起点和终点都要选';
    return;
  }
  if (pathSource.value === pathTarget.value) {
    pathMessage.value = '起点和终点不能相同';
    return;
  }
  pathLoading.value = true;
  pathMessage.value = '';
  try {
    const payload = await getAnalysisPath(pathSource.value, pathTarget.value);
    if (!payload.paths.length) {
      pathMessage.value = payload.message || '两个主体在图谱中不连通';
      pathResult.value = null;
    } else {
      pathResult.value = payload;
      reachResult.value = null;
      forceExplore.value = false;
      pendingFrame = 'visible';
    }
  } catch (error) {
    pathMessage.value = error instanceof Error ? error.message : '查询失败';
  } finally {
    pathLoading.value = false;
  }
}

// ===== 影响范围模式(问答联动/程序调用):中心+上下游多跳波及 =====
const reachResult = ref<{ center: AnalysisNodeBrief; up: ReachItem[][]; down: ReachItem[][] } | null>(null);

// 问答气泡「在图谱中查看」调用:画出某实体的波及图。
async function showImpact(nodeId: string) {
  try {
    const [down, up] = await Promise.all([
      getAnalysisReach(nodeId, 'downstream', 3),
      getAnalysisReach(nodeId, 'upstream', 3),
    ]);
    reachResult.value = { center: down.node, up: up.levels, down: down.levels };
    pathResult.value = null;
    pendingFrame = 'visible';
  } catch {
    reachResult.value = null;
  }
}

// 问答气泡「在图谱中查看」调用:画出两主体的关系链路。
async function showPath(sourceId: string, targetId: string) {
  pathFormOpen.value = true;
  pathSource.value = sourceId;
  pathTarget.value = targetId;
  reachResult.value = null;
  await runPathQuery();
}

defineExpose({ showImpact, showPath });

watch(
  backbone,
  (bb) => {
    if (expandedIds.value.size === 0) {
      expandedIds.value = new Set(bb.layerIds);
    }
  },
  { immediate: true },
);

const focusTarget = computed<GraphNode | null>(() => {
  if (forceExplore.value || pathResult.value || reachResult.value) {
    return null;
  }
  const node = backbone.value.byId.get(props.selectedNodeId);
  return node && ENTITY_TYPES.has(node.type) ? node : null;
});

// 当前可见子图:链路(NetworkX路径) / 聚焦(血缘链+关系对象) / 浏览(主干+已展开分支)。
const view = computed(() => {
  const { byId, children, parent } = backbone.value;
  const target = focusTarget.value;
  const visible = new Set<string>();

  // 影响范围模式:中心 + 上下游各级节点,连线由 buildOption 按追溯边单独绘制。
  if (reachResult.value) {
    visible.add(reachResult.value.center.id);
    for (const levels of [reachResult.value.up, reachResult.value.down]) {
      for (const level of levels) {
        for (const item of level) {
          visible.add(item.id);
        }
      }
    }
    return {
      byId,
      visible,
      structuralLinks: [] as { source: string; target: string }[],
      semanticEdges: [] as GraphPayload['edges'],
      isFocus: false,
      isPath: true, // 复用链路模式的渲染开关(标签恒显/无+N/无聚合弧)
    };
  }

  // 链路模式:只显示路径上的节点,连线由 buildOption 按 steps 单独绘制。
  if (pathResult.value) {
    for (const path of pathResult.value.paths) {
      for (const node of path.nodes) {
        visible.add(node.id);
      }
    }
    return {
      byId,
      visible,
      structuralLinks: [] as { source: string; target: string }[],
      semanticEdges: [] as GraphPayload['edges'],
      isFocus: false,
      isPath: true,
    };
  }

  if (target) {
    visible.add(target.id);
    let cur: string | undefined = parent.get(target.id);
    while (cur && !isLayer(cur)) {
      visible.add(cur);
      cur = parent.get(cur);
    }
    for (const child of children.get(target.id) || []) {
      visible.add(child);
    }
    for (const edge of props.graph.edges) {
      if (STRUCTURAL.has(edge.type)) {
        continue;
      }
      if (edge.source === target.id) {
        visible.add(edge.target);
      } else if (edge.target === target.id) {
        visible.add(edge.source);
      }
    }
  } else {
    for (const id of backbone.value.layerIds) {
      visible.add(id);
    }
    const queue = [...backbone.value.layerIds];
    let i = 0;
    while (i < queue.length) {
      const id = queue[i++];
      if (!expandedIds.value.has(id)) {
        continue;
      }
      for (const child of children.get(id) || []) {
        if (!visible.has(child)) {
          visible.add(child);
          queue.push(child);
        }
      }
    }
  }

  const structuralLinks: { source: string; target: string }[] = [];
  for (const [p, cs] of children) {
    if (!visible.has(p) || (isLayer(p) && !target)) {
      continue; // 浏览模式列标题不连线,列的归属由位置表达
    }
    if (isLayer(p)) {
      continue;
    }
    for (const c of cs) {
      if (visible.has(c)) {
        structuralLinks.push({ source: p, target: c });
      }
    }
  }
  const semanticEdges = props.graph.edges.filter(
    (edge) => !STRUCTURAL.has(edge.type) && visible.has(edge.source) && visible.has(edge.target),
  );

  return { byId, visible, structuralLinks, semanticEdges, isFocus: !!target, isPath: false };
});

const viewNodeCount = computed(() => [...view.value.visible].filter((id) => !isLayer(id)).length);
const viewEdgeCount = computed(() => {
  if (reachResult.value) {
    const count = (levels: ReachItem[][]) => levels.reduce((total, level) => total + level.length, 0);
    return count(reachResult.value.up) + count(reachResult.value.down);
  }
  if (pathResult.value) {
    return pathResult.value.paths.reduce((total, path) => total + path.steps.length, 0);
  }
  return (
    view.value.structuralLinks.length +
    view.value.semanticEdges.length +
    (view.value.isFocus ? 0 : l1EdgeSummary.value.length)
  );
});

// 链路视图布局:每条路径一行,自左向右;同一节点出现在多条路径时取首个位置。
const PATH_DX = 460;
const PATH_DY = 340;
// 影响范围布局:中心居中,上游各级向左、下游各级向右,级内纵向排开。
const REACH_DX = 520;
const REACH_DY = 130;

// 节点坐标:链路模式按行排;聚焦模式同心环;浏览模式用"永久家坐标"。
const positions = computed(() => {
  const { children } = backbone.value;
  const { visible, isFocus } = view.value;

  if (reachResult.value) {
    const pos = new Map<string, { x: number; y: number }>();
    pos.set(reachResult.value.center.id, { x: 0, y: 0 });
    const place = (levels: ReachItem[][], sign: 1 | -1) => {
      levels.forEach((level, levelIndex) => {
        level.forEach((item, i) => {
          if (!pos.has(item.id)) {
            pos.set(item.id, {
              x: sign * (levelIndex + 1) * REACH_DX,
              y: (i - (level.length - 1) / 2) * REACH_DY,
            });
          }
        });
      });
    };
    place(reachResult.value.down, 1);
    place(reachResult.value.up, -1);
    return pos;
  }

  if (pathResult.value) {
    const pos = new Map<string, { x: number; y: number }>();
    pathResult.value.paths.forEach((path, row) => {
      path.nodes.forEach((node, index) => {
        if (!pos.has(node.id)) {
          pos.set(node.id, { x: index * PATH_DX, y: row * PATH_DY });
        }
      });
    });
    return pos;
  }

  if (!isFocus) {
    return homes.value;
  }

  const pos = new Map<string, { x: number; y: number }>();
  const centerId = props.selectedNodeId;
  const adjacency = new Map<string, Set<string>>();
  const link = (a: string, b: string) => {
    if (!adjacency.has(a)) {
      adjacency.set(a, new Set());
    }
    adjacency.get(a)!.add(b);
  };
  for (const [p, cs] of children) {
    if (!visible.has(p)) {
      continue;
    }
    for (const c of cs) {
      if (visible.has(c)) {
        link(p, c);
        link(c, p);
      }
    }
  }
  for (const edge of props.graph.edges) {
    if (!STRUCTURAL.has(edge.type) && visible.has(edge.source) && visible.has(edge.target)) {
      link(edge.source, edge.target);
      link(edge.target, edge.source);
    }
  }
  const depth = new Map<string, number>([[centerId, 0]]);
  const rings = new Map<number, string[]>();
  const queue = [centerId];
  let i = 0;
  while (i < queue.length) {
    const id = queue[i++];
    const d = depth.get(id)!;
    if (d > 0) {
      if (!rings.has(d)) {
        rings.set(d, []);
      }
      rings.get(d)!.push(id);
    }
    for (const next of adjacency.get(id) || []) {
      if (!depth.has(next)) {
        depth.set(next, d + 1);
        queue.push(next);
      }
    }
  }
  pos.set(centerId, { x: 0, y: 0 });
  for (const [d, ids] of rings) {
    const step = (2 * Math.PI) / Math.max(1, ids.length);
    ids.forEach((id, k) => {
      const angle = -Math.PI / 2 + k * step;
      pos.set(id, { x: d * RING_STEP * Math.cos(angle), y: d * RING_STEP * Math.sin(angle) });
    });
  }
  let stray = 0;
  for (const id of visible) {
    if (!pos.has(id)) {
      pos.set(id, { x: 0, y: (rings.size + 1) * RING_STEP + ++stray * 36 });
    }
  }
  return pos;
});

// 尺寸单位=世界坐标单位(与行距同体系),渲染时按基准比例换算成像素,缩放时等比不重叠。
function styleFor(id: string) {
  if (isLayer(id)) {
    const name = id.slice(LAYER_PREFIX.length);
    return { size: 72, color: LAYER_COLORS[name] || '#475569', font: 15, weight: 700 };
  }
  const node = backbone.value.byId.get(id);
  if (!node) {
    return { size: 46, color: '#94a3b8', font: 12, weight: 400 };
  }
  if (node.type === 'IndustryNode') {
    const l3 = (node.node_l3 || '').trim();
    const l2 = (node.node_l2 || '').trim();
    if (l3) {
      return { size: 54, color: '#94a3b8', font: 12, weight: 400 };
    }
    if (l2) {
      return { size: 62, color: '#64748b', font: 12, weight: 500 };
    }
    return { size: 90, color: LAYER_COLORS[normalizeLayer(node.layer)] || '#475569', font: 13, weight: 650 };
  }
  if (node.type === 'ProductService') {
    return { size: 50, color: '#0ea5e9', font: 12, weight: 400 };
  }
  if (node.type === 'Company') {
    return { size: 46, color: '#d97706', font: 12, weight: 400 };
  }
  return { size: 44, color: '#a855f7', font: 12, weight: 400 };
}

// 世界单位 → 像素的基准比例(zoom=1 时)。
function baseScale() {
  const vw = chartRef.value?.clientWidth || 800;
  const vh = chartRef.value?.clientHeight || 600;
  return Math.min(vw / (WORLD.x1 - WORLD.x0), vh / (WORLD.y1 - WORLD.y0));
}

function nodeName(id: string) {
  return isLayer(id) ? id.slice(LAYER_PREFIX.length) : backbone.value.byId.get(id)?.name || id;
}

function buildOption() {
  const { byId, visible, structuralLinks, semanticEdges, isFocus, isPath } = view.value;
  const { children } = backbone.value;
  const pos = positions.value;

  const unit = baseScale();
  const { parent } = backbone.value;
  const nodes: Record<string, unknown>[] = [...visible].map((id) => {
    const style = styleFor(id);
    const childCount = children.get(id)?.length ?? 0;
    const collapsible = !isFocus && !isPath && !isLayer(id) && childCount > 0 && !expandedIds.value.has(id);
    const isSelected = id === props.selectedNodeId;
    const point = pos.get(id) || { x: 0, y: 0 };
    // L1 以下的展开子级:语义缩放,拉远时只留圆点不显字(文字是固定像素,拉远会压到邻居)。
    // 链路模式节点少,标签恒显。
    const p = parent.get(id);
    const deep = !isFocus && !isPath && !isLayer(id) && p !== undefined && !isLayer(p);
    return {
      id,
      name: collapsible ? `${nodeName(id)}  +${childCount}` : nodeName(id),
      x: point.x,
      y: point.y,
      symbolSize: (isSelected ? style.size + 22 : style.size) * unit,
      itemStyle: {
        color: style.color,
        borderColor: isSelected ? '#f59e0b' : collapsible ? '#f59e0b' : '#ffffff',
        borderWidth: isSelected ? 4 : collapsible ? 2 : 1.5,
        borderType: collapsible && !isSelected ? 'dashed' : 'solid',
      },
      label: {
        show: deep ? deepLabelsShown : true,
        fontSize: style.font,
        fontWeight: isSelected ? 700 : style.weight,
        // 聚焦环:中心标签放下方,左半边朝左,右半边朝右,三个方向互不叠字。
        position: isFocus
          ? isSelected
            ? ('bottom' as const)
            : point.x < -10
              ? ('left' as const)
              : ('right' as const)
          : ('right' as const),
      },
      tooltip: {
        formatter: isLayer(id)
          ? `<strong>${nodeName(id)}</strong>`
          : `<strong>${byId.get(id)?.name || ''}</strong><br/>${
              byId.get(id)?.summary || byId.get(id)?.description || ''
            }${collapsible ? `<br/><em>点击展开 ${childCount} 项</em>` : ''}`,
      },
    };
  });

  // 两个隐形锚点撑住世界边界 → zoom=1 的基准比例恒定,相机计算才可预测。
  nodes.push(
    ...[
      { id: '__anchor0', x: WORLD.x0, y: WORLD.y0 },
      { id: '__anchor1', x: WORLD.x1, y: WORLD.y1 },
    ].map((a) => ({
      ...a,
      name: '',
      symbolSize: 0,
      silent: true,
      itemStyle: { opacity: 0 },
      label: { show: false },
      tooltip: { show: false },
    })),
  );

  const structural = structuralLinks.map((link) => ({
    source: link.source,
    target: link.target,
    lineStyle: { color: '#cbd5e1', width: 1.2, opacity: 0.7, curveness: 0 },
    label: { show: false },
    tooltip: { show: false }, // 结构边的"A > B"提示没信息量,关掉
  }));

  const showSemanticLabel = semanticEdges.length <= 40;
  const semantic = semanticEdges.map((edge) => ({
    source: edge.source,
    target: edge.target,
    value: formatEdgeType(edge.type, edge.name),
    lineStyle: { color: SEMANTIC_COLORS[edge.type] || '#94a3b8', width: 1.8, opacity: 0.85, curveness: 0.18 },
    label: {
      show: showSemanticLabel,
      formatter: formatEdgeType(edge.type, edge.name),
      color: SEMANTIC_COLORS[edge.type] || '#64748b',
    },
  }));

  // 浏览模式:把实体间关系聚合到 L1 环节层面,画成跨列灰弧,展示"哪些环节之间关系密"。
  const aggregated =
    isFocus || isPath
      ? []
      : l1EdgeSummary.value
          .filter((e) => visible.has(e.source) && visible.has(e.target))
          .map((e) => ({
            source: e.source,
            target: e.target,
            lineStyle: {
              color: '#94a3b8',
              width: Math.min(0.8 + Math.log2(e.count + 1) * 0.7, 3),
              opacity: 0.18,
              curveness: 0.32,
            },
            label: { show: false },
            tooltip: { formatter: `${nodeName(e.source)} → ${nodeName(e.target)}：${e.count} 条关系` },
          }));

  // 链路模式:按 NetworkX 返回的 steps 画边,带关系名。
  const pathLinks = !pathResult.value
    ? []
    : pathResult.value.paths.flatMap((path) =>
        path.steps.map((step) => ({
          // 箭头按边的真实业务方向画:reverse 时掉头(华为云支撑华为,箭头指向华为)。
          source: step.direction === 'reverse' ? step.target.id : step.source.id,
          target: step.direction === 'reverse' ? step.source.id : step.target.id,
          lineStyle: {
            color: SEMANTIC_COLORS[step.relation_type] || '#64748b',
            width: 2.2,
            opacity: 0.9,
            curveness: 0,
          },
          label: {
            show: true,
            formatter: formatEdgeType(step.relation_type, step.relation_name),
            color: SEMANTIC_COLORS[step.relation_type] || '#64748b',
          },
          tooltip: { formatter: step.summary || formatEdgeType(step.relation_type, step.relation_name) },
        })),
      );

  // 影响范围模式:上游边 item→via(业务流向中心),下游边 via→item(中心流向下游)。
  const reachLinks = !reachResult.value
    ? []
    : (['down', 'up'] as const).flatMap((direction) =>
        reachResult.value![direction].flatMap((level) =>
          level.map((item) => ({
            source: direction === 'down' ? item.via_id : item.id,
            target: direction === 'down' ? item.id : item.via_id,
            lineStyle: {
              color: SEMANTIC_COLORS[item.relation_type] || '#64748b',
              width: 1.8,
              opacity: 0.85,
              curveness: 0.08,
            },
            label: {
              show: true,
              formatter: formatEdgeType(item.relation_type, item.relation_name),
              color: SEMANTIC_COLORS[item.relation_type] || '#64748b',
            },
          })),
        ),
      );

  return {
    tooltip: {
      trigger: 'item',
      confine: true,
      backgroundColor: '#ffffff',
      borderColor: '#e2e8f0',
      borderWidth: 1,
      textStyle: { color: '#0f172a', fontSize: 12 },
      extraCssText: 'box-shadow: 0 6px 18px rgba(15, 23, 42, 0.14); border-radius: 8px; max-width: 340px; white-space: normal;',
    },
    series: [
      {
        type: 'graph',
        layout: 'none', // 坐标全部自算,节点永不移动;交互只动"相机"(zoom/center)
        roam: true,
        nodeScaleRatio: 1, // 节点随缩放等比缩放,几何关系恒定
        draggable: false,
        data: nodes,
        links: reachResult.value ? reachLinks : isPath ? pathLinks : [...aggregated, ...structural, ...semantic],
        zoom: 1,
        center: [(WORLD.x0 + WORLD.x1) / 2, (WORLD.y0 + WORLD.y1) / 2] as [number, number],
        label: { color: '#0f172a', position: 'right' },
        edgeSymbol: ['none', 'arrow'],
        edgeSymbolSize: [0, 7],
        edgeLabel: { fontSize: 11, backgroundColor: 'rgba(255,255,255,0.85)', borderRadius: 4, padding: [1, 4] },
        emphasis: { focus: 'none', scale: false, lineStyle: { width: 3 } },
        animationDurationUpdate: 300,
      },
    ],
  };
}

// ===== 相机:唯一会"动"的东西 =====
let flyToken = 0;
let pendingFrame: string[] | 'visible' | null = 'visible';
let firstRender = true;
// 语义缩放状态:当前缩放级别下是否显示子级标签(主干视图默认拉远,先隐藏)。
let deepLabelsShown = false;

function pxPerWorld() {
  return baseScale() * currentCamera().zoom;
}

// 缩放跨过阈值时切换子级标签的显隐(重渲染保相机)。
function syncDeepLabels() {
  if (!chart) {
    return;
  }
  const show = pxPerWorld() >= DEEP_LABEL_PPW;
  if (show !== deepLabelsShown) {
    deepLabelsShown = show;
    renderChart();
  }
}

function currentCamera(): { zoom: number; center: [number, number] } {
  const series = (chart?.getOption()?.series as Array<{ zoom?: number; center?: number[] }>)?.[0];
  return {
    zoom: series?.zoom ?? 1,
    center: (series?.center as [number, number]) ?? [(WORLD.x0 + WORLD.x1) / 2, (WORLD.y0 + WORLD.y1) / 2],
  };
}

// 计算能框住指定节点集的 zoom/center(留出标签边距)。
// minScale:框分支时保证缩放不低于标签阈值,刚展开的子级必须带名字(框不全可以拖,名字不能没)。
function cameraFor(ids: string[], minScale?: number): { zoom: number; center: [number, number] } | null {
  if (!chartRef.value) {
    return null;
  }
  const pos = positions.value;
  const pts = ids.map((id) => pos.get(id)).filter((p): p is { x: number; y: number } => !!p);
  if (!pts.length) {
    return null;
  }
  const x0 = Math.min(...pts.map((p) => p.x)) - 110;
  const x1 = Math.max(...pts.map((p) => p.x)) + 360; // 右侧标签
  const y0 = Math.min(...pts.map((p) => p.y)) - 120;
  const y1 = Math.max(...pts.map((p) => p.y)) + 120;
  const vw = chartRef.value.clientWidth || 800;
  const vh = chartRef.value.clientHeight || 600;
  const base = Math.min(vw / (WORLD.x1 - WORLD.x0), vh / (WORLD.y1 - WORLD.y0));
  let scale = Math.min(vw / (x1 - x0), vh / (y1 - y0), 0.62); // 别放太大
  if (minScale) {
    // 保证标签可见:框住区域太大时宁可框不全(顶部对齐,可拖动看其余),也不缩到没名字。
    scale = Math.max(scale, minScale);
  }
  const center: [number, number] = [(x0 + x1) / 2, (y0 + y1) / 2];
  if (minScale && vh / scale < y1 - y0) {
    center[1] = y0 + vh / scale / 2 - 40; // 纵向框不全:对齐顶部(父节点在上)
  }
  return { zoom: Math.max(scale / base, 0.5), center };
}

// 平滑飞行:480ms 缓动插值 zoom/center。
function flyTo(target: { zoom: number; center: [number, number] }) {
  if (!chart) {
    return;
  }
  const from = currentCamera();
  const token = ++flyToken;
  const start = performance.now();
  const duration = 480;
  const ease = (t: number) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
  const step = (now: number) => {
    if (token !== flyToken || !chart) {
      return;
    }
    const t = Math.min(1, (now - start) / duration);
    const k = ease(t);
    chart.setOption({
      series: [
        {
          zoom: from.zoom + (target.zoom - from.zoom) * k,
          center: [
            from.center[0] + (target.center[0] - from.center[0]) * k,
            from.center[1] + (target.center[1] - from.center[1]) * k,
          ],
        },
      ],
    });
    if (t < 1) {
      requestAnimationFrame(step);
    } else {
      syncDeepLabels(); // 飞行到位后按新缩放级别决定子级标签显隐
    }
  };
  requestAnimationFrame(step);
}

// 手风琴:任意时刻只打开"到当前节点的一条路径"。
function exploreToggle(id: string) {
  const { parent, layerIds } = backbone.value;
  const wasOpen = expandedIds.value.has(id);
  const next = new Set(layerIds);
  let cur: string | undefined = wasOpen ? parent.get(id) : id;
  while (cur) {
    next.add(cur);
    cur = parent.get(cur);
  }
  expandedIds.value = next;
  return !wasOpen;
}

function resetTrunk() {
  pathResult.value = null;
  reachResult.value = null;
  pathMessage.value = '';
  forceExplore.value = true;
  expandedIds.value = new Set(backbone.value.layerIds);
  pendingFrame = 'visible';
}

function renderChart() {
  if (!props.active || !chartRef.value) {
    return;
  }
  if (!chart) {
    chart = echarts.init(chartRef.value);
    // 用户手动滚轮缩放/拖拽时同步语义缩放。
    chart.on('graphroam', () => {
      requestAnimationFrame(syncDeepLabels);
    });
    chart.on('click', (params) => {
      if (params.dataType !== 'node') {
        return;
      }
      const id = (params.data as { id?: string }).id;
      if (!id || isLayer(id) || id.startsWith('__anchor')) {
        return;
      }
      const node = backbone.value.byId.get(id);
      if (!node) {
        return;
      }
      internalSelect = true;
      // 链路/影响范围模式:点节点只同步画像,不切换视图(图保持在屏上)。
      if (pathResult.value || reachResult.value) {
        emit('selectNode', id);
        return;
      }
      if (node.type === 'IndustryNode') {
        const fromFocus = !!focusTarget.value;
        forceExplore.value = true;
        const kids = backbone.value.children.get(id) || [];
        if (fromFocus) {
          // 从聚焦模式点血缘链上的环节 = 回到那一级的分支视图(导航语义,不做展开/收起切换)。
          const next = new Set(backbone.value.layerIds);
          let cur: string | undefined = id;
          while (cur) {
            next.add(cur);
            cur = backbone.value.parent.get(cur);
          }
          expandedIds.value = next;
          pendingFrame = [id, ...kids];
        } else {
          const expanded = exploreToggle(id);
          if (expanded) {
            pendingFrame = [id, ...kids]; // 飞去看它和新展开的子级
          } else {
            const p = backbone.value.parent.get(id);
            pendingFrame = p ? [p, ...(backbone.value.children.get(p) || [])] : 'visible';
          }
        }
      } else {
        forceExplore.value = false; // 点实体 = 聚焦
        // 只以被点实体定镜头；完整上溯链仍保留，但不参与自动缩放，避免关系环被压得过小。
        pendingFrame = [id];
      }
      emit('selectNode', id);
    });
  }

  const keep = currentCamera();
  const option = buildOption();
  const series = option.series[0] as { zoom: number; center: [number, number] };
  if (firstRender) {
    // 首次直接定位到主干,不做飞行动画。
    const target = cameraFor([...view.value.visible]);
    if (target) {
      series.zoom = target.zoom;
      series.center = target.center;
    }
    pendingFrame = null;
    firstRender = false;
  } else {
    series.zoom = keep.zoom;
    series.center = keep.center;
  }
  chart.setOption(option, true);
  chart.resize();

  if (pendingFrame) {
    const ids = pendingFrame === 'visible' ? [...view.value.visible] : pendingFrame;
    // 框分支(数组)时强制标签可见的最低缩放;框全景('visible')不限。
    const minScale = pendingFrame !== 'visible' && !view.value.isFocus ? DEEP_LABEL_PPW * 1.08 : undefined;
    const target = cameraFor(ids, minScale);
    if (target) {
      flyTo(target);
    }
    pendingFrame = null;
  }
}

// 外部选中(侧边栏/搜索):切干净视图并飞过去。
watch(
  () => props.selectedNodeId,
  (id) => {
    if (internalSelect) {
      internalSelect = false;
      return;
    }
    if (!id) {
      return;
    }
    const node = backbone.value.byId.get(id);
    if (!node) {
      return;
    }
    pathResult.value = null; // 外部导航(侧边栏/搜索)退出链路/影响范围模式
    reachResult.value = null;
    if (node.type === 'IndustryNode') {
      forceExplore.value = true;
      const next = new Set(backbone.value.layerIds);
      let cur: string | undefined = backbone.value.parent.get(id);
      while (cur) {
        next.add(cur);
        cur = backbone.value.parent.get(cur);
      }
      expandedIds.value = next;
      const p = backbone.value.parent.get(id);
      pendingFrame = p && !isLayer(p) ? [p, ...(backbone.value.children.get(p) || [])] : [id];
    } else {
      forceExplore.value = false;
      // 搜索、侧栏或问答选中实体时也使用近景，与图内点击保持一致。
      pendingFrame = [id];
    }
  },
);

watch(
  () =>
    [
      props.active,
      props.selectedNodeId,
      props.graph,
      expandedIds.value,
      forceExplore.value,
      pathResult.value,
      reachResult.value,
    ] as const,
  async () => {
    await nextTick();
    renderChart();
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
