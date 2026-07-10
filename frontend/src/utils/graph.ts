import { CATEGORY_ORDER, LAYER_ORDER, SEGMENT_CATEGORY_MAP } from '@/config/app';
import type {
  AssessmentItem,
  CategoryGroup,
  EntityTypeGroup,
  GraphEdge,
  GraphNode,
  GraphPayload,
  LayerGroup,
  MapEntity,
  RelationSummaryItem,
  SegmentGroup,
} from '@/types/graph';
import { formatEdgeType, formatNodeType, normalizeLayer } from '@/utils/format';

const ENTITY_TYPE_ORDER = ['Company', 'ProductService', 'Technology'];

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

export function groupByLayer(payload: GraphPayload): LayerGroup[] {
  const normalizedNodes = payload.nodes.map((node) => ({
    ...node,
    layer: normalizeLayer(node.layer),
  }));

  const nodeMap = buildNodeMap(normalizedNodes);
  const edgesByNode = buildEdgesByNode(payload.edges);
  const edgesBySegment = countEdgesBySegment(normalizedNodes, payload.edges);
  const assessmentsByEntity = buildAssessmentsByEntity(payload.assessments);
  const layerMap = new Map<string, Map<string, GraphNode[]>>();

  for (const node of normalizedNodes) {
    const layer = normalizeLayer(node.layer);
    const segment = node.segment || '未标注环节';

    if (!layerMap.has(layer)) {
      layerMap.set(layer, new Map());
    }

    const segmentMap = layerMap.get(layer);
    if (!segmentMap?.has(segment)) {
      segmentMap?.set(segment, []);
    }
    segmentMap?.get(segment)?.push(node);
  }

  const orderedLayers = [
    ...LAYER_ORDER.filter((layer) => layerMap.has(layer)),
    ...Array.from(layerMap.keys()).filter((layer) => !LAYER_ORDER.includes(layer)),
  ];

  return orderedLayers.map((layer) => {
    const segmentMap = layerMap.get(layer) || new Map<string, GraphNode[]>();
    const segments: SegmentGroup[] = Array.from(segmentMap.entries())
      .map(([name, nodes]) => {
        const sortedNodes = nodes.sort((a, b) => a.name.localeCompare(b.name, 'zh-CN'));
        const entities: MapEntity[] = sortedNodes.map((node) => ({
          ...node,
          relationSummary: buildRelationSummary(node.id, edgesByNode, nodeMap),
          assessments: assessmentsByEntity.get(node.id),
        }));

        // 环节自身的分析判断挂在该环节的 IndustrySegment 节点上。
        const segmentNode = sortedNodes.find((node) => node.type === 'IndustrySegment');

        return {
          name,
          nodes: sortedNodes,
          edgeCount: edgesBySegment.get(name) || 0,
          typeGroups: groupByType(entities),
          segmentNodeId: segmentNode?.id,
          assessments: segmentNode ? assessmentsByEntity.get(segmentNode.id) : undefined,
        };
      })
      .sort((a, b) => b.nodes.length - a.nodes.length || a.name.localeCompare(b.name, 'zh-CN'));

    return {
      layer,
      segments,
      categories: groupByCategory(layer, segments),
      nodeCount: segments.reduce((total, segment) => total + segment.nodes.length, 0),
      edgeCount: segments.reduce((total, segment) => total + segment.edgeCount, 0),
    };
  });
}

// 把层内环节按产业大类归组;未映射的环节(如支撑生态层)归入 name 为空的平铺组。
function groupByCategory(layer: string, segments: SegmentGroup[]): CategoryGroup[] {
  const buckets = new Map<string, SegmentGroup[]>();
  for (const segment of segments) {
    const category = SEGMENT_CATEGORY_MAP[segment.name] || '';
    if (!buckets.has(category)) {
      buckets.set(category, []);
    }
    buckets.get(category)?.push(segment);
  }

  const preferred = CATEGORY_ORDER[layer] || [];
  const orderedNames = [
    ...preferred.filter((name) => buckets.has(name)),
    ...Array.from(buckets.keys()).filter((name) => name && !preferred.includes(name)),
    ...(buckets.has('') ? [''] : []),
  ];

  return orderedNames.map((name) => {
    const groupSegments = buckets.get(name) || [];
    return {
      name,
      segments: groupSegments,
      nodeCount: groupSegments.reduce((total, segment) => total + segment.nodes.length, 0),
    };
  });
}

function countEdgesBySegment(nodes: GraphNode[], edges: GraphEdge[]) {
  const nodeMap = buildNodeMap(nodes);
  const result = new Map<string, number>();

  for (const edge of edges) {
    const source = nodeMap.get(edge.source);
    const target = nodeMap.get(edge.target);

    for (const node of [source, target]) {
      if (!node) {
        continue;
      }
      const segment = node.segment || '未标注环节';
      result.set(segment, (result.get(segment) || 0) + 1);
    }
  }

  return result;
}

export function getRelatedEdges(nodeId: string, edges: GraphEdge[]) {
  return edges.filter((edge) => edge.source === nodeId || edge.target === nodeId);
}
