import { LAYER_ORDER } from '@/config/app';
import type {
  AssessmentItem,
  EntityTypeGroup,
  GraphEdge,
  GraphNode,
  GraphPayload,
  MapEntity,
  MapL1Group,
  MapL2Card,
  MapLayerRow,
  RelationSummaryItem,
  TaxonomyGroup,
  TaxonomyLeaf,
} from '@/types/graph';
import { formatEdgeType, formatNodeType, normalizeLayer } from '@/utils/format';

const ENTITY_TYPE_ORDER = ['Company', 'ProductService', 'Technology'];

const PRODUCT_TYPES = new Set(['ProductService', 'Product']);
// 企业"生产/提供"产品的关系类型(v3 中文名"生产/提供",英文枚举 PRODUCES）。
const PRODUCE_EDGE_TYPES = new Set(['PRODUCES', 'PROVIDES_PRODUCT']);

// ===== v3:按 layer → node_l1 → node_l2 → node_l3 → 产品 → 企业 构建主链路 =====
export function buildTaxonomy(payload: GraphPayload): TaxonomyGroup[] {
  const nodeById = new Map(payload.nodes.map((node) => [node.id, node]));

  // 企业 → 它生产的产品id集合;产品 → 生产它的企业列表。
  const companiesByProduct = new Map<string, GraphNode[]>();
  const companyProducedSomething = new Set<string>();
  for (const edge of payload.edges) {
    if (!PRODUCE_EDGE_TYPES.has(edge.type)) {
      continue;
    }
    const source = nodeById.get(edge.source);
    const target = nodeById.get(edge.target);
    if (!source || !target) {
      continue;
    }
    // 方向:企业 → 产品
    const [company, product] =
      source.type === 'Company' && PRODUCT_TYPES.has(target.type)
        ? [source, target]
        : PRODUCT_TYPES.has(source.type) && target.type === 'Company'
          ? [target, source]
          : [null, null];
    if (!company || !product) {
      continue;
    }
    if (!companiesByProduct.has(product.id)) {
      companiesByProduct.set(product.id, []);
    }
    companiesByProduct.get(product.id)!.push(company);
    companyProducedSomething.add(company.id);
  }

  const layerMap = new Map<string, TaxonomyGroup>();

  const addLeaf = (node: GraphNode, leaf: TaxonomyLeaf) => {
    const layer = normalizeLayer(node.layer) || '未标注层级';
    const l1 = (node.node_l1 || '').trim() || '未标注';
    const l2 = (node.node_l2 || '').trim() || '未标注';
    const l3 = (node.node_l3 || '').trim() || '未标注';
    const layerGroup = ensureChild(layerMap, layer, layer, 'layer');
    const l1Group = ensureChildIn(layerGroup, l1, `${layer}/${l1}`, 'l1');
    const l2Group = ensureChildIn(l1Group, l2, `${layer}/${l1}/${l2}`, 'l2');
    const l3Group = ensureChildIn(l2Group, l3, `${layer}/${l1}/${l2}/${l3}`, 'l3');
    l3Group.leaves.push(leaf);
  };

  // 产品作为一级叶子,生产它的企业挂在它下面。
  for (const node of payload.nodes) {
    if (PRODUCT_TYPES.has(node.type)) {
      addLeaf(node, { node, companies: companiesByProduct.get(node.id) || [] });
    }
  }
  // 没有生产任何产品的"散装企业"(纯集成商/服务商)直接挂到 L3。
  for (const node of payload.nodes) {
    if (node.type === 'Company' && !companyProducedSomething.has(node.id)) {
      addLeaf(node, { node, companies: [] });
    }
  }

  const layers = [...layerMap.values()];
  layers.sort((a, b) => layerRank(a.name) - layerRank(b.name));
  layers.forEach(sortTaxonomy);
  layers.forEach(countTaxonomy);
  return layers;
}

function ensureChild(
  map: Map<string, TaxonomyGroup>,
  name: string,
  key: string,
  level: TaxonomyGroup['level'],
): TaxonomyGroup {
  let group = map.get(name);
  if (!group) {
    group = { key, name, level, children: [], leaves: [], nodeCount: 0 };
    map.set(name, group);
  }
  return group;
}

function ensureChildIn(
  parent: TaxonomyGroup,
  name: string,
  key: string,
  level: TaxonomyGroup['level'],
): TaxonomyGroup {
  let group = parent.children.find((child) => child.name === name);
  if (!group) {
    group = { key, name, level, children: [], leaves: [], nodeCount: 0 };
    parent.children.push(group);
  }
  return group;
}

function layerRank(layer: string) {
  const index = LAYER_ORDER.indexOf(layer);
  return index === -1 ? LAYER_ORDER.length : index;
}

function sortTaxonomy(group: TaxonomyGroup) {
  group.leaves.sort((a, b) => a.node.name.localeCompare(b.node.name, 'zh-CN'));
  group.children.sort((a, b) => countLeaves(b) - countLeaves(a) || a.name.localeCompare(b.name, 'zh-CN'));
  group.children.forEach(sortTaxonomy);
}

// 一个叶子 = 产品本身 + 它旗下企业,都计入数量。
function countLeaves(group: TaxonomyGroup): number {
  const leafCount = group.leaves.reduce((sum, leaf) => sum + 1 + leaf.companies.length, 0);
  return leafCount + group.children.reduce((sum, child) => sum + countLeaves(child), 0);
}

function countTaxonomy(group: TaxonomyGroup): number {
  group.nodeCount = countLeaves(group);
  group.children.forEach(countTaxonomy);
  return group.nodeCount;
}

// 价值标记的展示优先级：越靠前越先展示（利润池/控制点是商业分析的核心）。
const ASSESSMENT_PRIORITY = [
  '利润池',
  '控制点强度',
  '进入壁垒',
  '风险水平',
  '市场空间',
  '国产替代机会',
  '合作价值',
  '价值作用',
];

function assessmentRank(type: string) {
  const index = ASSESSMENT_PRIORITY.indexOf(type);
  return index === -1 ? ASSESSMENT_PRIORITY.length : index;
}

// 按优先级取前 N 条分析判断，供地图/树状视图挂价值徽章。
export function topAssessments(items: AssessmentItem[] | undefined, limit: number) {
  if (!items?.length) {
    return [];
  }
  return [...items].sort((a, b) => assessmentRank(a.type) - assessmentRank(b.type)).slice(0, limit);
}

function buildAssessmentsByEntity(assessments: AssessmentItem[] | undefined) {
  const map = new Map<string, AssessmentItem[]>();
  for (const item of assessments || []) {
    const key = item.target_entity_id;
    if (!key) {
      continue;
    }
    if (!map.has(key)) {
      map.set(key, []);
    }
    map.get(key)?.push(item);
  }
  return map;
}

export function buildNodeMap(nodes: GraphNode[]) {
  return new Map(nodes.map((node) => [node.id, node]));
}

function buildEdgesByNode(edges: GraphEdge[]): Map<string, GraphEdge[]> {
  const map = new Map<string, GraphEdge[]>();

  for (const edge of edges) {
    for (const nodeId of [edge.source, edge.target]) {
      if (!map.has(nodeId)) {
        map.set(nodeId, []);
      }
      map.get(nodeId)?.push(edge);
    }
  }

  return map;
}

function buildRelationSummary(
  nodeId: string,
  edgesByNode: Map<string, GraphEdge[]>,
  nodeMap: Map<string, GraphNode>,
): RelationSummaryItem[] {
  const edges = edgesByNode.get(nodeId) || [];

  return edges.map((edge) => {
    const counterpartId = edge.source === nodeId ? edge.target : edge.source;
    return {
      edgeId: edge.id,
      label: formatEdgeType(edge.type, edge.name),
      counterpartId,
      counterpartName: nodeMap.get(counterpartId)?.name || counterpartId,
    };
  });
}

function groupByType(entities: MapEntity[]): EntityTypeGroup[] {
  const buckets = new Map<string, MapEntity[]>();

  for (const entity of entities) {
    const key = entity.type || '其他';
    if (!buckets.has(key)) {
      buckets.set(key, []);
    }
    buckets.get(key)?.push(entity);
  }

  const orderedTypes = [
    ...ENTITY_TYPE_ORDER.filter((type) => buckets.has(type)),
    ...Array.from(buckets.keys()).filter((type) => !ENTITY_TYPE_ORDER.includes(type)),
  ];

  return orderedTypes.map((type) => ({
    type,
    label: formatNodeType(type),
    nodes: buckets.get(type) || [],
  }));
}

// 骨架归属边:地图实体 chip 的关联摘要里排除(「对应企业 xx环节」没信息量),只展示业务关系。
const MAP_SKELETON_EDGES = new Set(['HAS_SUBNODE', 'PART_OF_NODE', 'HAS_PRODUCT', 'HAS_COMPANY']);

// ===== v3 产业地图:层 → L1 分区 → L2 卡片 → 实体(产品/企业) =====
export function buildIndustryMap(payload: GraphPayload): MapLayerRow[] {
  const nodeMap = buildNodeMap(payload.nodes);
  const edgesByNode = buildEdgesByNode(
    payload.edges.filter((edge) => !MAP_SKELETON_EDGES.has(edge.type)),
  );
  const assessmentsByEntity = buildAssessmentsByEntity(payload.assessments);

  // L1/L2 骨架节点索引:用于挂环节级分析判断与点击选中。
  const l1Nodes = new Map<string, GraphNode>();
  const l2Nodes = new Map<string, GraphNode>();
  for (const node of payload.nodes) {
    if (node.type !== 'IndustryNode') {
      continue;
    }
    const layer = normalizeLayer(node.layer);
    const l1 = (node.node_l1 || '').trim();
    const l2 = (node.node_l2 || '').trim();
    const l3 = (node.node_l3 || '').trim();
    if (l1 && !l2 && !l3) {
      l1Nodes.set(`${layer}/${l1}`, node);
    } else if (l1 && l2 && !l3) {
      l2Nodes.set(`${layer}/${l1}/${l2}`, node);
    }
  }

  // 实体(产品/企业)按 layer → L1 → L2 归组。
  const layerMap = new Map<string, Map<string, Map<string, MapEntity[]>>>();
  for (const node of payload.nodes) {
    if (node.type !== 'ProductService' && node.type !== 'Company') {
      continue;
    }
    const layer = normalizeLayer(node.layer) || '未标注层级';
    const l1 = (node.node_l1 || '').trim() || '未标注';
    const l2 = (node.node_l2 || '').trim() || '未标注';
    if (!layerMap.has(layer)) {
      layerMap.set(layer, new Map());
    }
    const l1Map = layerMap.get(layer)!;
    if (!l1Map.has(l1)) {
      l1Map.set(l1, new Map());
    }
    const l2Map = l1Map.get(l1)!;
    if (!l2Map.has(l2)) {
      l2Map.set(l2, []);
    }
    l2Map.get(l2)!.push({
      ...node,
      relationSummary: buildRelationSummary(node.id, edgesByNode, nodeMap),
      assessments: assessmentsByEntity.get(node.id),
    });
  }

  const orderedLayers = [
    ...LAYER_ORDER.filter((layer) => layerMap.has(layer)),
    ...[...layerMap.keys()].filter((layer) => !LAYER_ORDER.includes(layer)),
  ];

  return orderedLayers.map((layer) => {
    const l1Map = layerMap.get(layer)!;
    const groups: MapL1Group[] = [...l1Map.entries()]
      .map(([l1, l2Map]) => {
        const cards: MapL2Card[] = [...l2Map.entries()]
          .map(([l2, entities]) => {
            entities.sort(
              (a, b) =>
                (a.type === 'Company' ? 1 : 0) - (b.type === 'Company' ? 1 : 0) ||
                a.name.localeCompare(b.name, 'zh-CN'),
            );
            const l2Node = l2Nodes.get(`${layer}/${l1}/${l2}`);
            return {
              key: `${layer}/${l1}/${l2}`,
              name: l2,
              nodeId: l2Node?.id,
              assessments: l2Node ? assessmentsByEntity.get(l2Node.id) : undefined,
              typeGroups: groupByType(entities),
              entityCount: entities.length,
            };
          })
          .sort((a, b) => b.entityCount - a.entityCount || a.name.localeCompare(b.name, 'zh-CN'));

        return {
          key: `${layer}/${l1}`,
          name: l1,
          nodeId: l1Nodes.get(`${layer}/${l1}`)?.id,
          cards,
          entityCount: cards.reduce((total, card) => total + card.entityCount, 0),
        };
      })
      .sort((a, b) => b.entityCount - a.entityCount || a.name.localeCompare(b.name, 'zh-CN'));

    return {
      layer,
      groups,
      entityCount: groups.reduce((total, group) => total + group.entityCount, 0),
    };
  });
}

export function getRelatedEdges(nodeId: string, edges: GraphEdge[]) {
  return edges.filter((edge) => edge.source === nodeId || edge.target === nodeId);
}
