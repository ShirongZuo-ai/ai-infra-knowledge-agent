import { ANSWER_TYPE_LABELS, EDGE_TYPE_LABELS, LAYER_LABEL_MAP, NODE_TYPE_LABELS } from '@/config/app';

export function normalizeLayer(layer: string) {
  return LAYER_LABEL_MAP[layer] || layer || '未标注层级';
}

export function formatNodeType(type: string) {
  return NODE_TYPE_LABELS[type] || type || '未知类型';
}

export function formatEdgeType(type: string, name?: string) {
  return name || EDGE_TYPE_LABELS[type] || type || '关系';
}

export function formatScore(score: number | string | undefined) {
  if (score === undefined || score === '') {
    return '未评分';
  }
  return `${score}/5`;
}

export function compactText(value: string | undefined, fallback = '暂无说明') {
  const text = (value || '').trim();
  return text || fallback;
}

export function formatAnswerType(type: string) {
  return ANSWER_TYPE_LABELS[type] || type || '综合分析';
}

export function formatBoundaryPart(value: string | string[] | undefined) {
  if (!value) {
    return '';
  }
  return Array.isArray(value) ? value.join('、') : value;
}
