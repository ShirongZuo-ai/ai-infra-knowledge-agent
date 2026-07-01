import { LAYER_ORDER } from '@/config/app';
import type { GraphEdge, GraphNode, GraphPayload, LayerGroup, SegmentGroup } from '@/types/graph';
import { normalizeLayer } from '@/utils/format';

export function buildNodeMap(nodes: GraphNode[]) {
  return new Map(nodes.map((node) => [node.id, node]));
}

export function groupByLayer(payload: GraphPayload): LayerGroup[] {
  const normalizedNodes = payload.nodes.map((node) => ({
    ...node,
    layer: normalizeLayer(node.layer),
  }));

  const edgesBySegment = countEdgesBySegment(normalizedNodes, payload.edges);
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
      .map(([name, nodes]) => ({
        name,
        nodes: nodes.sort((a, b) => a.name.localeCompare(b.name, 'zh-CN')),
        edgeCount: edgesBySegment.get(name) || 0,
      }))
      .sort((a, b) => b.nodes.length - a.nodes.length || a.name.localeCompare(b.name, 'zh-CN'));

    return {
      layer,
      segments,
      nodeCount: segments.reduce((total, segment) => total + segment.nodes.length, 0),
      edgeCount: segments.reduce((total, segment) => total + segment.edgeCount, 0),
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
