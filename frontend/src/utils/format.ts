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

export function formatScore(score: number | string | undefined | null) {
  // CSV 里偶有 "null"/"None" 字面量，视同未评分，避免界面出现 "null/5"。
  const text = String(score ?? '').trim().toLowerCase();
  if (!text || text === 'null' || text === 'none') {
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

// 按实体类型给出自然的指代词，用于推荐问题文案（这家企业/这个技术/这个产品…）。
export function entitySubject(type: string) {
  switch (type) {
    case 'Company':
      return '这家企业';
    case 'Technology':
      return '这个技术';
    case 'Product':
    case 'ProductService':
      return '这个产品';
    case 'IndustryNode':
    case 'IndustrySegment':
      return '这个环节';
    case 'PolicyStandard':
      return '这条政策';
    default:
      return '它';
  }
}

export function formatBoundaryPart(value: string | string[] | undefined) {
  if (!value) {
    return '';
  }
  return Array.isArray(value) ? value.join('、') : value;
}
