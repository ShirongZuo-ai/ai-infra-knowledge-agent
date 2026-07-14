<template>
  <aside class="detail-panel">
    <div class="panel-title">
      <div>
        <span class="eyebrow">{{ isIndustryNode ? '产业环节' : '实体画像' }}</span>
        <h2>{{ node?.name || '未选择实体' }}</h2>
      </div>
      <el-tag
        v-if="node"
        effect="dark"
        class="type-badge"
        :color="typeColor(node.type)"
      >
        {{ formatNodeType(node.type) }}
      </el-tag>
    </div>

    <el-skeleton v-if="loading" :rows="8" animated />
    <el-empty v-else-if="!detail" :image-size="80" description="请选择左侧或图谱中的实体" />

    <template v-else>
      <p class="detail-panel__summary">
        {{ compactText(detail.node.summary || detail.node.description) }}
      </p>

      <!-- 环节:显示节点路径与下辖规模;实体:显示所在环节与上下游 -->
      <div v-if="isIndustryNode" class="meta-grid">
        <div>
          <span>层级</span>
          <strong>{{ detail.node.layer || '未标注' }}</strong>
        </div>
        <div>
          <span>节点路径</span>
          <strong>{{ nodePath }}</strong>
        </div>
        <div>
          <span>下级环节</span>
          <strong>{{ subNodeCount }}</strong>
        </div>
        <div>
          <span>产品·企业</span>
          <strong>{{ productCompanyCount }}</strong>
        </div>
      </div>
      <div v-else class="meta-grid">
        <div>
          <span>层级</span>
          <strong>{{ detail.node.layer || '未标注' }}</strong>
        </div>
        <div>
          <span>所在环节</span>
          <strong>{{ entitySegment }}</strong>
        </div>
        <div>
          <span>上游</span>
          <strong>{{ detail.upstream_nodes.length }}</strong>
        </div>
        <div>
          <span>下游</span>
          <strong>{{ detail.downstream_nodes.length }}</strong>
        </div>
      </div>

      <!-- 推荐问题：点击直接进入右下角问答，且已带上当前实体 -->
      <section class="profile-block profile-block--ask">
        <header class="profile-block__head">
          <span class="dot dot--blue" />
          推荐问题
        </header>
        <div class="ask-chips">
          <button
            v-for="item in recommendedQuestions"
            :key="item.key"
            type="button"
            class="ask-chip"
            @click="$emit('ask', item.question)"
          >
            <el-icon class="ask-chip__icon"><ChatLineRound /></el-icon>
            <span>{{ item.label }}</span>
            <el-icon class="ask-chip__arrow"><Right /></el-icon>
          </button>
        </div>
      </section>

      <!-- 关联实体分面：相关技术 / 产品服务 / 产业环节 / 相关企业 / 投资合作 -->
      <section
        v-for="group in neighborGroups"
        :key="group.key"
        class="profile-block"
      >
        <header class="profile-block__head">
          <span class="dot" :class="`dot--${group.dot}`" />
          {{ group.label }}
          <span class="profile-block__count">{{ group.items.length }}</span>
        </header>
        <div class="neighbor-chips">
          <button
            v-for="item in group.items"
            :key="item.node.id"
            type="button"
            class="neighbor-chip"
            :title="`${item.node.name} · ${item.relationLabel}`"
            @click="$emit('selectNode', item.node.id)"
          >
            <span class="neighbor-chip__name">{{ item.node.name }}</span>
            <span class="neighbor-chip__rel">
              {{ item.direction === 'out' ? '→' : '←' }} {{ item.relationLabel }}
            </span>
          </button>
        </div>
      </section>

      <!-- 分析判断（利润池 / 控制点强度 等） -->
      <section v-if="assessments.length" class="profile-block">
        <header class="profile-block__head">
          <span class="dot dot--amber" />
          分析判断
          <span class="profile-block__count">{{ assessments.length }}</span>
        </header>
        <div class="assess-list">
          <div v-for="item in assessments" :key="item.id" class="assess-card">
            <div class="assess-card__head">
              <strong>{{ item.type || '分析判断' }}</strong>
              <em :class="valueLevelClass(item.value_level)">{{ item.value_level || '待确认' }}</em>
            </div>
            <p>{{ compactText(item.summary || item.basis) }}</p>
          </div>
        </div>
      </section>

      <!-- 证据来源 -->
      <section class="profile-block">
        <header class="profile-block__head">
          <span class="dot dot--teal" />
          证据来源
          <span class="profile-block__count">{{ detail.evidence.length }}</span>
        </header>
        <EvidenceList :evidence="detail.evidence.slice(0, evidenceLimit)" />
        <el-empty
          v-if="detail.evidence.length === 0"
          :image-size="48"
          description="暂无证据"
        />
        <button
          v-if="detail.evidence.length > evidenceLimit"
          type="button"
          class="profile-more"
          @click="evidenceLimit = detail.evidence.length"
        >
          展开剩余 {{ detail.evidence.length - evidenceLimit }} 条证据 ▼
        </button>
      </section>
    </template>
  </aside>
</template>

<script setup lang="ts">
import { ChatLineRound, Right } from '@element-plus/icons-vue';
import { computed, ref, watch } from 'vue';

import EvidenceList from '@/components/EvidenceList.vue';
import type { AssessmentItem, GraphNode, GraphPayload, NodeDetailPayload } from '@/types/graph';
import { compactText, entitySubject, formatEdgeType, formatNodeType } from '@/utils/format';

const props = defineProps<{
  node: GraphNode | null;
  detail: NodeDetailPayload | null;
  graph: GraphPayload;
  loading: boolean;
}>();

defineEmits<{
  ask: [question: string];
  selectNode: [nodeId: string];
}>();

const EVIDENCE_LIMIT = 4;
const evidenceLimit = ref(EVIDENCE_LIMIT);

// 换实体时收起证据，避免上一实体的展开状态串味。
watch(
  () => props.node?.id,
  () => {
    evidenceLimit.value = EVIDENCE_LIMIT;
  },
);

const TYPE_COLORS: Record<string, string> = {
  Company: '#d97706',
  Technology: '#7c3aed',
  ProductService: '#2563eb',
  Product: '#2563eb',
  IndustryNode: '#475569',
  IndustrySegment: '#059669',
  PolicyStandard: '#dc2626',
};

// 点环节(IndustryNode)与点实体走不同画像:环节看结构与下辖,实体看关系与上下游。
const isIndustryNode = computed(() => props.node?.type === 'IndustryNode');

// 环节的节点路径:L1 › L2 › L3,取到它自身所在的一级为止。
const nodePath = computed(() => {
  const node = props.detail?.node;
  if (!node) {
    return '未标注';
  }
  const parts = [node.node_l1, node.node_l2, node.node_l3]
    .map((part) => (part || '').trim())
    .filter(Boolean);
  return parts.length ? parts.join(' › ') : '未标注';
});

// 实体的所在环节:最细一级优先。
const entitySegment = computed(() => {
  const node = props.detail?.node;
  const segment = [node?.node_l3, node?.node_l2, node?.node_l1, node?.segment]
    .map((part) => (part || '').trim())
    .find(Boolean);
  return segment || '未标注';
});

// 环节下辖规模:沿结构边(HAS_SUBNODE/HAS_PRODUCT/HAS_COMPANY)统计整棵子树,
// 与产业地图上的"N 个实体"口径一致(产品/企业多挂在 L3,只数直接子级会显示 0 造成困惑)。
const STRUCTURE_EDGE_TYPES = new Set(['HAS_SUBNODE', 'HAS_PRODUCT', 'HAS_COMPANY']);

const industryNodeStats = computed(() => {
  const rootId = props.detail?.node.id;
  if (!rootId || !isIndustryNode.value) {
    return { subNodes: 0, entities: 0 };
  }
  const typeById = new Map(props.graph.nodes.map((item) => [item.id, item.type]));
  const children = new Map<string, string[]>();
  for (const edge of props.graph.edges) {
    if (!STRUCTURE_EDGE_TYPES.has(edge.type)) {
      continue;
    }
    if (!children.has(edge.source)) {
      children.set(edge.source, []);
    }
    children.get(edge.source)!.push(edge.target);
  }

  let subNodes = 0;
  let entities = 0;
  const seen = new Set<string>([rootId]);
  const queue = [rootId];
  let index = 0;
  while (index < queue.length) {
    for (const childId of children.get(queue[index++]) || []) {
      if (seen.has(childId)) {
        continue;
      }
      seen.add(childId);
      queue.push(childId);
      const type = typeById.get(childId);
      if (type === 'IndustryNode') {
        subNodes += 1;
      } else if (type === 'ProductService' || type === 'Company') {
        entities += 1;
      }
    }
  }
  return { subNodes, entities };
});

const subNodeCount = computed(() => industryNodeStats.value.subNodes);
const productCompanyCount = computed(() => industryNodeStats.value.entities);

function typeColor(type: string) {
  return TYPE_COLORS[type] || '#475569';
}

const INVEST_COOP_TYPES = new Set(['INVESTS_IN', 'PARTNERS_WITH']);
const INVEST_COOP_NAME = /投资|合作/;

interface NeighborItem {
  node: GraphNode;
  relationLabel: string;
  direction: 'out' | 'in';
}

interface NeighborGroup {
  key: string;
  label: string;
  dot: string;
  items: NeighborItem[];
}

// 按「关联对象类型 / 关系性质」把邻居拆成画像分面。
const neighborGroups = computed<NeighborGroup[]>(() => {
  const detail = props.detail;
  if (!detail) {
    return [];
  }

  const nodeMap: Record<string, GraphNode> = {};
  for (const item of [detail.node, ...detail.upstream_nodes, ...detail.downstream_nodes]) {
    if (item) {
      nodeMap[item.id] = item;
    }
  }

  const groups: Record<string, NeighborGroup & { seen: Set<string> }> = {
    tech: { key: 'tech', label: '相关技术', dot: 'violet', items: [], seen: new Set() },
    product: { key: 'product', label: '产品与服务', dot: 'blue', items: [], seen: new Set() },
    segment: { key: 'segment', label: '相关产业环节', dot: 'teal', items: [], seen: new Set() },
    company: { key: 'company', label: '相关企业', dot: 'amber', items: [], seen: new Set() },
    invest: { key: 'invest', label: '投资与合作', dot: 'danger', items: [], seen: new Set() },
    other: { key: 'other', label: '其他关联', dot: 'muted', items: [], seen: new Set() },
  };

  for (const edge of detail.related_edges) {
    const selfId = detail.node.id;
    const otherId = edge.source === selfId ? edge.target : edge.source;
    const otherNode = nodeMap[otherId];
    if (!otherNode) {
      continue;
    }

    const isInvestCoop =
      INVEST_COOP_TYPES.has(edge.type) || INVEST_COOP_NAME.test(edge.name || '');
    let bucket = groups.other;
    if (isInvestCoop) {
      bucket = groups.invest;
    } else if (otherNode.type === 'Technology') {
      bucket = groups.tech;
    } else if (otherNode.type === 'ProductService' || otherNode.type === 'Product') {
      bucket = groups.product;
    } else if (otherNode.type === 'IndustrySegment' || otherNode.type === 'IndustryNode') {
      bucket = groups.segment;
    } else if (otherNode.type === 'Company') {
      bucket = groups.company;
    }

    if (bucket.seen.has(otherNode.id)) {
      continue;
    }
    bucket.seen.add(otherNode.id);
    bucket.items.push({
      node: otherNode,
      relationLabel: formatEdgeType(edge.type, edge.name),
      direction: edge.source === selfId ? 'out' : 'in',
    });
  }

  return Object.values(groups).filter((group) => group.items.length > 0);
});

const assessments = computed<AssessmentItem[]>(() => props.detail?.assessments || []);

interface Recommended {
  key: string;
  label: string;
  question: string;
}

// 三条推荐问题随实体类型/名称动态生成，点击后带着实体名进入问答。
const recommendedQuestions = computed<Recommended[]>(() => {
  const node = props.node;
  if (!node) {
    return [];
  }
  const subject = entitySubject(node.type);
  const relLabel =
    node.type === 'Company'
      ? '它和哪些技术、产品有关？'
      : node.type === 'IndustrySegment' || node.type === 'IndustryNode'
        ? '这个环节有哪些产品和企业？'
        : '它和哪些实体有关？';
  return [
    {
      key: 'why',
      label: `${subject}为什么重要？`,
      question: `关于${node.name}：${subject}为什么重要？在 AI 基建产业链里处于什么位置？`,
    },
    {
      key: 'relation',
      label: relLabel,
      question: `关于${node.name}：${relLabel}上下游关系是什么？`,
    },
    {
      key: 'evidence',
      label: '相关证据在哪里？',
      question: `关于${node.name}：相关的证据和资料来源有哪些？`,
    },
  ];
});

function valueLevelClass(level: string) {
  if (['高', '强', '很强'].some((k) => level?.includes(k))) {
    return 'level--high';
  }
  if (['低', '弱'].some((k) => level?.includes(k))) {
    return 'level--low';
  }
  return 'level--mid';
}
</script>
