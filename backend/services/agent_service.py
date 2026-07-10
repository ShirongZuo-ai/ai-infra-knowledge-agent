import re
from typing import Any, Dict, List, Optional, Set

from backend.services.llm_client import generate_structured_answer, is_llm_configured
from backend.services.search_service import search_graph


ANSWER_TYPES = {
    "comprehensive": "综合产业分析",
    "industry_structure": "industry_structure",
    "position": "entity_positioning",
    "relation": "relation_query",
    "evidence": "evidence_query",
    "profit": "profit_pool_analysis",
    "control": "control_point_analysis",
    "risk": "risk_analysis",
}

DOMAIN_TERMS = [
    "NVIDIA",
    "H100",
    "CUDA",
    "AI芯片",
    "GPU",
    "HBM",
    "AI服务器",
    "数据中心",
    "智算中心",
    "云算力",
    "大模型",
    "液冷",
    "浪潮信息",
    "利润池",
    "控制点",
    "进入壁垒",
    "风险",
    "上游基础层",
    "中游设施层",
    "下游服务层",
    "支撑生态层",
]

STOP_WORDS = {
    "ai",
    "的",
    "是",
    "在",
    "和",
    "与",
    "及",
    "中",
    "有哪些",
    "什么",
    "为什么",
    "如何",
    "属于",
    "处于",
    "环节",
    "产业链",
    "基建",
}

COMPREHENSIVE_TERMS = {
    "综合分析",
    "为什么重要",
    "产业价值",
    "竞争优势",
    "产业地位",
    "战略价值",
    "进入机会",
    "进入决策",
    "想进入",
    "进入AI",
    "进入 AI",
    "上下游依赖",
}
PROFIT_TERMS = {"利润池", "利润", "高利润", "赚钱", "毛利", "价值", "利润空间"}
CONTROL_TERMS = {"控制点", "卡点", "壁垒", "进入壁垒", "关键资源", "控制力"}
RISK_TERMS = {"风险", "不确定性", "约束"}
EVIDENCE_TERMS = {"证据", "依据", "来源", "支撑"}
RELATION_TERMS = {"上下游", "上游", "下游", "关系", "依赖", "供应"}
POSITION_TERMS = {"位置", "定位", "属于", "处于", "哪个环节"}
INDUSTRY_STRUCTURE_TERMS = {
    "层级",
    "分层",
    "产业链结构",
    "产业结构",
    "上游",
    "中游",
    "下游",
    "支撑生态",
    "上游基础层",
    "中游设施层",
    "下游服务层",
}

PROFIT_ASSESSMENT_TYPES = {"利润池"}
CONTROL_ASSESSMENT_TYPES = {"控制点强度"}
MARKET_OPPORTUNITY_ASSESSMENT_TYPES = {"市场空间"}
ENTRY_BARRIER_ASSESSMENT_TYPES = {"进入壁垒"}
DOMESTIC_SUBSTITUTION_ASSESSMENT_TYPES = {"国产替代机会"}
COOPERATION_VALUE_ASSESSMENT_TYPES = {"合作价值"}
RISK_ASSESSMENT_TYPES = {"风险水平"}
ASSESSMENT_TYPE_ALIASES = {
    "profit_pool": "利润池",
    "profit-pool": "利润池",
    "利润池": "利润池",
    "control_point": "控制点强度",
    "control_points": "控制点强度",
    "控制点": "控制点强度",
    "控制点强度": "控制点强度",
    "entry_barrier": "进入壁垒",
    "进入壁垒": "进入壁垒",
    "risk": "风险水平",
    "风险": "风险水平",
    "风险水平": "风险水平",
    "market_opportunity": "市场空间",
    "市场机会": "市场空间",
    "市场空间": "市场空间",
    "domestic_substitution": "国产替代机会",
    "国产替代": "国产替代机会",
    "国产替代机会": "国产替代机会",
    "cooperation_value": "合作价值",
    "合作价值": "合作价值",
}

SIMPLE_CONTEXT_LIMITS = {
    "entities": 10,
    "relations": 12,
    "evidence": 8,
    "assessments": 4,
}
COMPREHENSIVE_CONTEXT_LIMITS = {
    "entities": 20,
    "relations": 20,
    "evidence": 15,
    "assessments": 8,
}


def rule_agent_answer(graph: Dict[str, List[Dict[str, Any]]], question: str) -> Dict[str, Any]:
    answer_type = _classify_question(question)
    if answer_type == ANSWER_TYPES["industry_structure"]:
        return _industry_structure_answer(graph, question)

    context = build_agent_context(graph, question, answer_type=answer_type)
    answer = _build_answer(
        answer_type,
        context["entities"],
        context["relations"],
        context["assessments"],
        context["profit_pool"],
        context["control_points"],
        context["market_opportunity"],
        context["entry_barriers"],
        context["domestic_substitution"],
        context["cooperation_value"],
        context["risks"],
    )

    expose_all_analysis = answer_type == ANSWER_TYPES["comprehensive"]
    expose_profit = expose_all_analysis or answer_type == ANSWER_TYPES["profit"]
    expose_control = expose_all_analysis or answer_type == ANSWER_TYPES["control"]
    expose_risk = expose_all_analysis or answer_type == ANSWER_TYPES["risk"]
    return {
        "question": question,
        "answer_type": answer_type,
        "answer": answer,
        "industry_boundary": context["industry_boundary"],
        "entities": context["entities"],
        "relations": context["relations"],
        "evidence": context["evidence"],
        "assessments": context["assessments"],
        "profit_pool": context["profit_pool"] if expose_profit else [],
        "control_points": context["control_points"] if expose_control else [],
        "market_opportunity": context["market_opportunity"] if expose_profit else [],
        "entry_barriers": context["entry_barriers"] if expose_control else [],
        "domestic_substitution": context["domestic_substitution"] if expose_control else [],
        "cooperation_value": context["cooperation_value"] if expose_control else [],
        "risks": context["risks"] if expose_risk else [],
        "analysis_dimensions": _build_analysis_dimensions(context),
        "limitations": _build_limitations_for_context(context),
    }


def build_agent_context(
    graph: Dict[str, List[Dict[str, Any]]],
    question: str,
    context_entity_id: Optional[str] = None,
    matched_entities: Optional[List[Dict[str, Any]]] = None,
    answer_type: Optional[str] = None,
) -> Dict[str, Any]:
    keywords = _extract_keywords(question)
    nodes: List[Dict[str, Any]] = []
    relations: List[Dict[str, Any]] = []
    evidence: List[Dict[str, Any]] = []
    assessments: List[Dict[str, Any]] = []
    context_entity = None

    nodes_by_id = _node_map(graph)
    if context_entity_id:
        context_entity = nodes_by_id.get(context_entity_id)
        if context_entity:
            nodes.append(context_entity)
    if matched_entities:
        nodes.extend(matched_entities)

    for keyword in keywords:
        result = search_graph(graph, keyword)
        nodes.extend(result.get("nodes", []))
        relations.extend(result.get("edges", []))
        evidence.extend(result.get("evidence", []))
        assessments.extend(result.get("assessments", []))

    nodes = _sort_nodes_for_question(question, _dedupe_by_id(nodes))
    directly_matched_node_ids = _exact_question_node_ids(question, nodes)
    relations = _dedupe_by_id(relations)
    evidence = _dedupe_by_id(evidence)
    assessments = _dedupe_by_id(assessments)

    inherited_segment_ids = {
        node["id"] for node in _segment_nodes_for_entities(graph, nodes)
        if node.get("id") not in directly_matched_node_ids
    }
    nodes = _sort_nodes_for_question(question, _dedupe_by_id(nodes + _segment_nodes_for_entities(graph, nodes)))
    node_ids = {node["id"] for node in nodes}
    related_relations = _related_relations(graph, node_ids)
    relations = _dedupe_by_id(relations + related_relations)
    nodes = _sort_nodes_for_question(question, _dedupe_by_id(nodes + _expand_entities_from_relations(graph, [], relations)))
    new_segment_nodes = _segment_nodes_for_entities(graph, nodes)
    inherited_segment_ids.update(
        node["id"] for node in new_segment_nodes
        if node.get("id") not in directly_matched_node_ids
    )
    nodes = _sort_nodes_for_question(question, _dedupe_by_id(nodes + new_segment_nodes))
    node_ids = {node["id"] for node in nodes}
    inherited_segment_ids.update(
        node["id"] for node in nodes
        if node.get("type") == "IndustrySegment"
        and node.get("id") not in directly_matched_node_ids
    )

    profit_pool = _select_assessments(graph, PROFIT_ASSESSMENT_TYPES, node_ids)
    control_points = _select_assessments(graph, CONTROL_ASSESSMENT_TYPES, node_ids)
    market_opportunity = _select_assessments(graph, MARKET_OPPORTUNITY_ASSESSMENT_TYPES, node_ids)
    entry_barriers = _select_assessments(graph, ENTRY_BARRIER_ASSESSMENT_TYPES, node_ids)
    domestic_substitution = _select_assessments(graph, DOMESTIC_SUBSTITUTION_ASSESSMENT_TYPES, node_ids)
    cooperation_value = _select_assessments(graph, COOPERATION_VALUE_ASSESSMENT_TYPES, node_ids)
    risks = _select_assessments(graph, RISK_ASSESSMENT_TYPES, node_ids)

    if answer_type in {ANSWER_TYPES["profit"], ANSWER_TYPES["comprehensive"]}:
        assessments = _dedupe_by_id(assessments + profit_pool + market_opportunity)
    if answer_type in {ANSWER_TYPES["control"], ANSWER_TYPES["comprehensive"]}:
        assessments = _dedupe_by_id(
            assessments
            + control_points
            + entry_barriers
            + domestic_substitution
            + cooperation_value
        )
    if answer_type in {ANSWER_TYPES["risk"], ANSWER_TYPES["comprehensive"]}:
        assessments = _dedupe_by_id(assessments + risks)
    if answer_type not in {
        ANSWER_TYPES["profit"],
        ANSWER_TYPES["control"],
        ANSWER_TYPES["risk"],
        ANSWER_TYPES["comprehensive"],
    }:
        scoped_assessments = [
            item for item in graph.get("assessments", [])
            if item.get("target_entity_id") in node_ids
        ]
        assessments = _dedupe_by_id(assessments + scoped_assessments)

    selected_assessments = _dedupe_by_id(
        assessments
        + profit_pool
        + control_points
        + market_opportunity
        + entry_barriers
        + domestic_substitution
        + cooperation_value
        + risks
    )
    inherited_segment_ids.update(
        item.get("target_entity_id")
        for item in selected_assessments
        if nodes_by_id.get(item.get("target_entity_id"), {}).get("type") == "IndustrySegment"
        and item.get("target_entity_id") not in directly_matched_node_ids
    )

    scope_node_ids = directly_matched_node_ids
    scope_segment_ids = inherited_segment_ids
    assessments = _annotate_assessments(assessments, scope_node_ids, scope_segment_ids)
    profit_pool = _annotate_assessments(profit_pool, scope_node_ids, scope_segment_ids)
    control_points = _annotate_assessments(control_points, scope_node_ids, scope_segment_ids)
    market_opportunity = _annotate_assessments(market_opportunity, scope_node_ids, scope_segment_ids)
    entry_barriers = _annotate_assessments(entry_barriers, scope_node_ids, scope_segment_ids)
    domestic_substitution = _annotate_assessments(domestic_substitution, scope_node_ids, scope_segment_ids)
    cooperation_value = _annotate_assessments(cooperation_value, scope_node_ids, scope_segment_ids)
    risks = _annotate_assessments(risks, scope_node_ids, scope_segment_ids)

    evidence = _dedupe_by_id(
        evidence
        + _evidence_for_nodes(graph, nodes)
        + _evidence_for_relations(graph, relations)
        + _evidence_for_assessments(graph, assessments)
    )

    nodes = _sort_nodes_for_question(question, _dedupe_by_id(nodes + _nodes_for_assessments(graph, assessments)))
    entities = _expand_entities_from_relations(graph, nodes, relations)
    entities = _sort_nodes_for_question(question, entities)

    context = {
        "question": question,
        "context_entity": context_entity,
        "industry_boundary": _build_industry_boundary(entities),
        "entities": entities,
        "relations": relations,
        "evidence": evidence,
        "assessments": assessments,
        "profit_pool": profit_pool,
        "control_points": control_points,
        "market_opportunity": market_opportunity,
        "entry_barriers": entry_barriers,
        "domestic_substitution": domestic_substitution,
        "cooperation_value": cooperation_value,
        "risks": risks,
    }
    return _cap_context(context, answer_type or ANSWER_TYPES["position"])


def deepseek_agent_answer(graph: Dict[str, List[Dict[str, Any]]], question: str) -> Dict[str, Any]:
    rule_result = rule_agent_answer(graph, question)
    llm_context = _build_llm_context(rule_result)
    llm_result = generate_structured_answer(question, llm_context)
    return _merge_deepseek_result(rule_result, llm_result)


def _classify_question(question: str) -> str:
    if _has_any(question, COMPREHENSIVE_TERMS):
        return ANSWER_TYPES["comprehensive"]
    if _has_any(question, PROFIT_TERMS):
        return ANSWER_TYPES["profit"]
    if _has_any(question, CONTROL_TERMS):
        return ANSWER_TYPES["control"]
    if _has_any(question, RISK_TERMS):
        return ANSWER_TYPES["risk"]
    if _has_any(question, EVIDENCE_TERMS):
        return ANSWER_TYPES["evidence"]
    if _has_any(question, INDUSTRY_STRUCTURE_TERMS) and not _has_any(question, RELATION_TERMS):
        return ANSWER_TYPES["industry_structure"]
    if _has_any(question, RELATION_TERMS):
        return ANSWER_TYPES["relation"]
    if _has_any(question, POSITION_TERMS):
        return ANSWER_TYPES["position"]
    return ANSWER_TYPES["position"]


def _extract_keywords(question: str) -> List[str]:
    tokens = re.findall(r"[A-Za-z0-9_]+|[\u4e00-\u9fff]{2,}", question)
    keywords = []
    for token in tokens:
        normalized = token.lower()
        if normalized not in STOP_WORDS and len(token) <= 14 and token not in keywords:
            keywords.append(token)

    compact_question = re.sub(r"\s+", "", question.lower())
    for term in DOMAIN_TERMS:
        if term.lower() in compact_question and term not in keywords:
            keywords.append(term)
    return keywords or [question]


def _has_any(question: str, terms: Set[str]) -> bool:
    return any(term in question for term in terms)


def _dedupe_by_id(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    seen = set()
    result = []
    for item in items:
        item_id = item.get("id")
        if item_id and item_id not in seen:
            seen.add(item_id)
            result.append(item)
    return result


def _limit_by_id(items: List[Dict[str, Any]], limit: int) -> List[Dict[str, Any]]:
    return _dedupe_by_id(items)[:limit]


def _cap_context(context: Dict[str, Any], answer_type: str) -> Dict[str, Any]:
    limits = (
        COMPREHENSIVE_CONTEXT_LIMITS
        if answer_type == ANSWER_TYPES["comprehensive"]
        else SIMPLE_CONTEXT_LIMITS
    )
    capped = dict(context)
    capped["entities"] = _limit_by_id(context.get("entities", []), limits["entities"])
    entity_ids = {item.get("id") for item in capped["entities"]}

    scoped_relations = [
        item for item in context.get("relations", [])
        if item.get("source") in entity_ids or item.get("target") in entity_ids
    ]
    capped["relations"] = _limit_by_id(scoped_relations or context.get("relations", []), limits["relations"])

    if answer_type == ANSWER_TYPES["profit"]:
        assessment_priority = context.get("profit_pool", []) + context.get("market_opportunity", [])
    elif answer_type == ANSWER_TYPES["control"]:
        assessment_priority = (
            context.get("control_points", [])
            + context.get("entry_barriers", [])
            + context.get("domestic_substitution", [])
            + context.get("cooperation_value", [])
        )
    elif answer_type == ANSWER_TYPES["risk"]:
        assessment_priority = context.get("risks", [])
    else:
        assessment_priority = (
            context.get("profit_pool", [])
            + context.get("control_points", [])
            + context.get("market_opportunity", [])
            + context.get("entry_barriers", [])
            + context.get("risks", [])
            + context.get("domestic_substitution", [])
            + context.get("cooperation_value", [])
        )
    priority_assessments = _dedupe_by_id(assessment_priority + context.get("assessments", []))
    capped["assessments"] = _limit_by_id(priority_assessments, limits["assessments"])
    kept_assessment_ids = {item.get("id") for item in capped["assessments"]}

    for key in [
        "profit_pool",
        "control_points",
        "market_opportunity",
        "entry_barriers",
        "domestic_substitution",
        "cooperation_value",
        "risks",
    ]:
        capped[key] = [
            item for item in context.get(key, [])
            if item.get("id") in kept_assessment_ids
        ]

    priority_evidence_ids = []
    for assessment in capped["assessments"]:
        priority_evidence_ids.extend(assessment.get("evidence_ids", []))
    for relation in capped["relations"]:
        priority_evidence_ids.extend(relation.get("evidence_ids", []))
    for entity in capped["entities"]:
        priority_evidence_ids.extend(entity.get("evidence_ids", []))

    evidence_by_id = {item.get("id"): item for item in context.get("evidence", [])}
    priority_evidence = [
        evidence_by_id[evidence_id]
        for evidence_id in priority_evidence_ids
        if evidence_id in evidence_by_id
    ]
    capped["evidence"] = _limit_by_id(
        priority_evidence + context.get("evidence", []),
        limits["evidence"],
    )
    capped["industry_boundary"] = _build_industry_boundary(capped["entities"])
    return capped


def _sort_nodes_for_question(question: str, nodes: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    compact_question = re.sub(r"\s+", "", question).lower()

    def score(item: tuple[int, Dict[str, Any]]) -> tuple[int, int]:
        index, node = item
        name = (node.get("name") or "").lower()
        compact_name = re.sub(r"\s+", "", name)
        node_id = (node.get("id") or "").lower()
        total = 0
        if compact_name and compact_name in compact_question:
            total += 120
        for token in re.findall(r"[a-z0-9]+", f"{name} {node_id}"):
            if len(token) >= 2 and token in compact_question:
                total += 30
        if node.get("type") == "IndustrySegment":
            total -= 5
        return total, -index

    return [node for _, node in sorted(enumerate(nodes), key=score, reverse=True)]


def _exact_question_node_ids(question: str, nodes: List[Dict[str, Any]]) -> Set[str]:
    compact_question = re.sub(r"\s+", "", question).lower()
    result = set()
    for node in nodes:
        compact_name = re.sub(r"\s+", "", (node.get("name") or "").lower())
        if compact_name and compact_name in compact_question:
            result.add(node["id"])
    return result


def _node_map(graph: Dict[str, List[Dict[str, Any]]]) -> Dict[str, Dict[str, Any]]:
    return {node["id"]: node for node in graph.get("nodes", [])}


def _related_relations(graph: Dict[str, List[Dict[str, Any]]], node_ids: Set[str]) -> List[Dict[str, Any]]:
    if not node_ids:
        return []
    return [
        edge for edge in graph.get("edges", [])
        if edge.get("source") in node_ids or edge.get("target") in node_ids
    ]


def _expand_entities_from_relations(
    graph: Dict[str, List[Dict[str, Any]]],
    nodes: List[Dict[str, Any]],
    relations: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    nodes_by_id = _node_map(graph)
    expanded = list(nodes)
    for relation in relations:
        for node_id in [relation.get("source"), relation.get("target")]:
            node = nodes_by_id.get(node_id)
            if node:
                expanded.append(node)
    return _dedupe_by_id(expanded)


def _nodes_for_assessments(
    graph: Dict[str, List[Dict[str, Any]]],
    assessments: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    nodes_by_id = _node_map(graph)
    result = []
    for assessment in assessments:
        node = nodes_by_id.get(assessment.get("target_entity_id"))
        if node:
            result.append(node)
    return _dedupe_by_id(result)


def _segment_nodes_for_entities(
    graph: Dict[str, List[Dict[str, Any]]],
    nodes: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    if not nodes:
        return []
    segment_names = {
        node.get("segment")
        for node in nodes
        if node.get("segment")
    }
    if not segment_names:
        return []
    return [
        node for node in graph.get("nodes", [])
        if node.get("type") == "IndustrySegment"
        and (
            node.get("name") in segment_names
            or node.get("segment") in segment_names
            or node.get("id") in segment_names
        )
    ]


def _normalize_assessment_type(value: str) -> str:
    normalized = (value or "").strip()
    return ASSESSMENT_TYPE_ALIASES.get(normalized, normalized)


def _annotate_assessments(
    assessments: List[Dict[str, Any]],
    direct_node_ids: Set[str],
    inherited_segment_ids: Set[str],
) -> List[Dict[str, Any]]:
    annotated = []
    for item in assessments:
        target_id = item.get("target_entity_id")
        copied = dict(item)
        if target_id in inherited_segment_ids and target_id not in direct_node_ids:
            copied["scope"] = "segment"
            copied["inherited_from"] = target_id
        else:
            copied["scope"] = "entity"
        annotated.append(copied)
    return _dedupe_by_id(annotated)


def _select_assessments(
    graph: Dict[str, List[Dict[str, Any]]],
    assessment_types: Set[str],
    node_ids: Set[str],
) -> List[Dict[str, Any]]:
    normalized_types = {_normalize_assessment_type(item) for item in assessment_types}
    candidates = [
        item for item in graph.get("assessments", [])
        if _normalize_assessment_type(item.get("type") or item.get("assessment_type", "")) in normalized_types
    ]
    if not node_ids:
        return candidates
    scoped = [item for item in candidates if item.get("target_entity_id") in node_ids]
    return scoped


def _industry_structure_answer(
    graph: Dict[str, List[Dict[str, Any]]],
    question: str,
) -> Dict[str, Any]:
    segments = [
        node for node in graph.get("nodes", [])
        if node.get("type") == "IndustrySegment"
    ]
    layer_order = ["上游基础层", "中游设施层", "下游服务层", "支撑生态层"]
    segments.sort(
        key=lambda node: (
            layer_order.index(node.get("layer")) if node.get("layer") in layer_order else len(layer_order),
            node.get("segment") or "",
            node.get("name") or "",
        )
    )
    segment_ids = {node["id"] for node in segments}
    relations = [
        edge for edge in graph.get("edges", [])
        if edge.get("source") in segment_ids or edge.get("target") in segment_ids
    ][:30]
    assessments = [
        item for item in graph.get("assessments", [])
        if item.get("target_entity_id") in segment_ids
    ]
    evidence = _dedupe_by_id(
        _evidence_for_nodes(graph, segments)
        + _evidence_for_relations(graph, relations)
        + _evidence_for_assessments(graph, assessments)
    )

    return {
        "question": question,
        "answer_type": ANSWER_TYPES["industry_structure"],
        "answer": _build_industry_structure_answer(segments),
        "industry_boundary": _build_industry_boundary(segments),
        "entities": segments,
        "relations": relations,
        "evidence": evidence,
        "assessments": assessments,
        "profit_pool": [],
        "control_points": [],
        "risks": [],
        "limitations": "当前 /api/agent 是规则版 Agent；产业链层级划分基于现有 CSV 图谱中的 layer、segment 和 entity_type 字段。",
    }


def _build_industry_structure_answer(segments: List[Dict[str, Any]]) -> str:
    grouped: Dict[str, List[str]] = {}
    for segment in segments:
        grouped.setdefault(segment.get("layer") or "未标注层级", []).append(
            segment.get("name") or segment.get("segment") or segment.get("id", "")
        )
    layer_order = ["上游基础层", "中游设施层", "下游服务层", "支撑生态层"]
    layer_parts = []
    for layer in layer_order:
        names = grouped.get(layer, [])
        if names:
            layer_parts.append(f"{layer}包括：{'、'.join(names)}")
    return (
        "AI 基建产业链当前按 layer / segment / entity_type 组织，"
        "其中 layer 表示产业层级，segment 表示产业环节，entity_type 表示实体类型。"
        "当前图谱采用四层结构：上游基础层、中游设施层、下游服务层、支撑生态层。"
        + (" " + "；".join(layer_parts) + "。" if layer_parts else "")
    )


def _evidence_for_nodes(
    graph: Dict[str, List[Dict[str, Any]]],
    nodes: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    evidence_by_id = {item["id"]: item for item in graph.get("evidence", [])}
    result = []
    node_ids = {node["id"] for node in nodes}
    for node in nodes:
        for evidence_id in node.get("evidence_ids", []):
            if evidence_id in evidence_by_id:
                result.append(evidence_by_id[evidence_id])
    for item in graph.get("evidence", []):
        if node_ids.intersection(item.get("related_node_ids", [])):
            result.append(item)
    return _dedupe_by_id(result)


def _evidence_for_relations(
    graph: Dict[str, List[Dict[str, Any]]],
    relations: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    evidence_by_id = {item["id"]: item for item in graph.get("evidence", [])}
    result = []
    for relation in relations:
        for evidence_id in relation.get("evidence_ids", []):
            if evidence_id in evidence_by_id:
                result.append(evidence_by_id[evidence_id])
    return _dedupe_by_id(result)


def _evidence_for_assessments(
    graph: Dict[str, List[Dict[str, Any]]],
    assessments: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    evidence_by_id = {item["id"]: item for item in graph.get("evidence", [])}
    result = []
    for assessment in assessments:
        for evidence_id in assessment.get("evidence_ids", []):
            if evidence_id in evidence_by_id:
                result.append(evidence_by_id[evidence_id])
    return _dedupe_by_id(result)


def _build_industry_boundary(nodes: List[Dict[str, Any]]) -> Dict[str, Any]:
    return {
        "industry": "AI基建",
        "layer": _single_or_list(node.get("layer") for node in nodes),
        "segment": _single_or_list(node.get("segment") for node in nodes),
        "entity_type": _single_or_list(node.get("type") for node in nodes),
        "industry_chain": "AI基建产业链",
        "industry_segment": _names_by_type(nodes, {"IndustrySegment"}),
        "technology": _names_by_type(nodes, {"Technology"}),
        "product_service": _names_by_type(nodes, {"ProductService", "Product"}),
        "company": _names_by_type(nodes, {"Company"}),
    }


def _single_or_list(values: Any) -> Any:
    unique = sorted({value for value in values if value})
    if len(unique) == 1:
        return unique[0]
    return unique


def _names_by_type(nodes: List[Dict[str, Any]], types: Set[str]) -> List[str]:
    return [node.get("name", "") for node in nodes if node.get("type") in types and node.get("name")]


def _build_answer(
    answer_type: str,
    nodes: List[Dict[str, Any]],
    relations: List[Dict[str, Any]],
    assessments: List[Dict[str, Any]],
    profit_pool: List[Dict[str, Any]],
    control_points: List[Dict[str, Any]],
    market_opportunity: List[Dict[str, Any]],
    entry_barriers: List[Dict[str, Any]],
    domestic_substitution: List[Dict[str, Any]],
    cooperation_value: List[Dict[str, Any]],
    risks: List[Dict[str, Any]],
) -> str:
    if answer_type == ANSWER_TYPES["comprehensive"]:
        return _build_comprehensive_answer(
            nodes,
            relations,
            assessments,
            profit_pool,
            control_points,
            market_opportunity,
            entry_barriers,
            domestic_substitution,
            cooperation_value,
            risks,
        )

    node_text = "、".join(
        f"{node.get('name')}（{node.get('layer') or '未标注层级'}，{node.get('segment') or '未标注环节'}）"
        for node in nodes[:5]
    )
    relation_text = "；".join(
        (relation.get("summary") or relation.get("description") or "").rstrip("。")
        for relation in relations[:3]
    )
    assessment_text = _format_assessments(assessments[:3])

    parts = ["基于当前 AI 基建产业链知识图谱，第二周 Agent 接口形成以下结构化回答："]
    if answer_type == ANSWER_TYPES["profit"] and profit_pool:
        parts.append(f"利润池判断：{_format_assessments(profit_pool[:5])}。")
    elif answer_type == ANSWER_TYPES["control"] and control_points:
        parts.append(f"控制点判断：{_format_assessments(control_points[:5])}。")
    elif answer_type == ANSWER_TYPES["risk"] and risks:
        parts.append(f"风险判断：{_format_assessments(risks[:5])}。")
    elif node_text:
        parts.append(f"产业链定位：{node_text}。")

    if relation_text:
        parts.append(f"相关关系：{relation_text}。")
    if assessment_text and answer_type not in {ANSWER_TYPES["profit"], ANSWER_TYPES["control"], ANSWER_TYPES["risk"]}:
        parts.append(f"相关分析判断：{assessment_text}。")
    if len(parts) == 1:
        parts.append("当前图谱中没有找到足够的结构化信息，需要继续补充实体、关系、证据或分析判断。")
    return "\n".join(parts)


def _build_comprehensive_answer(
    nodes: List[Dict[str, Any]],
    relations: List[Dict[str, Any]],
    assessments: List[Dict[str, Any]],
    profit_pool: List[Dict[str, Any]],
    control_points: List[Dict[str, Any]],
    market_opportunity: List[Dict[str, Any]],
    entry_barriers: List[Dict[str, Any]],
    domestic_substitution: List[Dict[str, Any]],
    cooperation_value: List[Dict[str, Any]],
    risks: List[Dict[str, Any]],
) -> str:
    primary = nodes[0] if nodes else {}
    primary_name = primary.get("name") or "该节点"
    position = (
        f"{primary_name}位于{primary.get('layer') or '未标注层级'}"
        f"的{primary.get('segment') or '未标注环节'}，"
        f"功能是{(primary.get('description') or primary.get('summary') or '当前图谱未补充详细功能说明').rstrip('。')}。"
    )
    relation_text = "；".join(
        (relation.get("summary") or relation.get("description") or "").rstrip("。")
        for relation in relations[:3]
        if relation.get("summary") or relation.get("description")
    )
    profit_text = _format_assessments(profit_pool[:3])
    control_text = _format_assessments(control_points[:3])
    market_text = _format_assessments(market_opportunity[:2])
    entry_text = _format_assessments(entry_barriers[:2])
    domestic_text = _format_assessments(domestic_substitution[:1])
    cooperation_text = _format_assessments(cooperation_value[:1])
    risk_text = _format_assessments(risks[:2])

    parts = [f"综合来看，{position}"]
    if relation_text:
        parts.append(f"从上下游关系看，{relation_text}。")
    if control_text:
        parts.append(f"控制点方面，当前 assessments 支持的判断包括：{control_text}。")
    else:
        parts.append("控制点方面，当前图谱未提供足够的控制点评估，不能直接下确定结论。")
    if entry_text:
        parts.append(f"进入壁垒方面，当前 assessments 单独给出的判断包括：{entry_text}。")
    if profit_text:
        parts.append(f"利润池方面，当前 assessments 支持的判断包括：{profit_text}。")
    else:
        parts.append("利润池方面，当前图谱没有足够数据支撑利润规模、毛利率或市场份额判断。")
    if market_text:
        parts.append(f"市场空间方面，当前 assessments 将其作为市场机会判断，而不是严格等同于利润池：{market_text}。")
    if domestic_text:
        parts.append(f"国产替代方面，相关判断包括：{domestic_text}。")
    if cooperation_text:
        parts.append(f"合作价值方面，相关判断包括：{cooperation_text}。")
    if risk_text:
        parts.append(f"风险边界方面，相关判断包括：{risk_text}。")
    if assessments:
        parts.append("上述结论仅基于已匹配的实体、关系、证据和 assessments，不外推未入库的市场数据。")
    return "\n".join(parts)


def _format_assessments(assessments: List[Dict[str, Any]]) -> str:
    return "；".join(
        f"{item.get('type', '分析判断')}（{item.get('value_level', '待确认')}）："
        f"{item.get('summary', '').rstrip('。')}"
        for item in assessments
    )


def _build_limitations() -> str:
    if is_llm_configured():
        return "当前 /api/agent 仍使用规则版 Agent 流程，尚未调用已配置的真实 LLM。"
    return "当前 /api/agent 是规则/模拟版 Agent，未接入真实大模型；输出受 graph.json 中结构化数据覆盖范围限制。"


def _build_limitations_for_context(context: Dict[str, Any]) -> str:
    notes = [_build_limitations()]
    if not context.get("evidence"):
        notes.append("当前图谱检索结果中没有直接证据，不能将回答视为完整事实结论。")
    if not context.get("profit_pool"):
        notes.append("当前上下文未匹配到利润池 assessment，不判断利润规模、毛利率或市场份额。")
    if not context.get("control_points"):
        notes.append("当前上下文未匹配到控制点 assessment，不直接判断控制力强弱。")
    return " ".join(notes)


def _build_analysis_dimensions(context: Dict[str, Any]) -> Dict[str, bool]:
    return {
        "positioning": bool(context.get("entities")),
        "upstream_downstream": bool(context.get("relations")),
        "evidence_supported": bool(context.get("evidence")),
        "profit_pool_supported": bool(context.get("profit_pool")),
        "control_point_supported": bool(context.get("control_points")),
        "market_opportunity_supported": bool(context.get("market_opportunity")),
        "entry_barrier_supported": bool(context.get("entry_barriers")),
    }


def _build_llm_context(rule_result: Dict[str, Any]) -> Dict[str, Any]:
    entities = rule_result.get("matched_nodes") or rule_result.get("entities", [])
    relations = rule_result.get("matched_edges") or rule_result.get("relations", [])
    is_comprehensive = rule_result.get("answer_type") == ANSWER_TYPES["comprehensive"]
    assessment_limit = 8 if is_comprehensive else 5
    return {
        "question": rule_result.get("question", ""),
        "answer_type": rule_result.get("answer_type", ""),
        "industry_boundary": rule_result.get("industry_boundary", {}),
        "nodes": [_summarize_node(item) for item in entities[:5]],
        "edges": [_summarize_edge(item) for item in relations[:8]],
        "evidence": [_summarize_evidence(item) for item in rule_result.get("evidence", [])[:8]],
        "assessments": [_summarize_assessment(item) for item in rule_result.get("assessments", [])[:assessment_limit]],
        "profit_pool": [_summarize_assessment(item) for item in rule_result.get("profit_pool", [])[:3]],
        "control_points": [_summarize_assessment(item) for item in rule_result.get("control_points", [])[:3]],
        "market_opportunity": [_summarize_assessment(item) for item in rule_result.get("market_opportunity", [])[:3]],
        "entry_barriers": [_summarize_assessment(item) for item in rule_result.get("entry_barriers", [])[:3]],
        "domestic_substitution": [_summarize_assessment(item) for item in rule_result.get("domestic_substitution", [])[:2]],
        "cooperation_value": [_summarize_assessment(item) for item in rule_result.get("cooperation_value", [])[:2]],
        "risks": [_summarize_assessment(item) for item in rule_result.get("risks", [])[:3]],
        "context_policy": (
            "只基于本上下文回答；不能编造上下文中不存在的实体、关系、证据或分析判断。"
            "profit_pool 只代表 assessment_type=利润池；market_opportunity 只代表市场空间，不能直接等同利润池。"
            "control_points 只代表控制点强度；entry_barriers、domestic_substitution、cooperation_value 需单独表述，不能统称控制点。"
            "scope=segment 表示该判断来自产业环节继承，不是节点直接评估。"
        ),
        "limitations": rule_result.get("limitations", ""),
    }


def _merge_deepseek_result(
    rule_result: Dict[str, Any],
    llm_result: Dict[str, Any],
) -> Dict[str, Any]:
    limitations = str(llm_result.get("limitations") or "")
    if not rule_result.get("evidence"):
        missing_evidence_note = "当前图谱检索结果中没有直接证据，回答仅基于已有结构化节点、关系或分析判断。"
        limitations = f"{limitations} {missing_evidence_note}".strip()

    result = {
        "question": rule_result.get("question", ""),
        "answer_type": llm_result.get("answer_type") or rule_result.get("answer_type"),
        "answer": llm_result.get("answer") or rule_result.get("answer", ""),
        "industry_boundary": rule_result.get("industry_boundary", {}),
        "entities": rule_result.get("entities", []),
        "relations": rule_result.get("relations", []),
        "evidence": rule_result.get("evidence", []),
        "assessments": rule_result.get("assessments", []),
        "profit_pool": rule_result.get("profit_pool", []),
        "control_points": rule_result.get("control_points", []),
        "market_opportunity": rule_result.get("market_opportunity", []),
        "entry_barriers": rule_result.get("entry_barriers", []),
        "domestic_substitution": rule_result.get("domestic_substitution", []),
        "cooperation_value": rule_result.get("cooperation_value", []),
        "risks": rule_result.get("risks", []),
        "analysis_dimensions": rule_result.get("analysis_dimensions", {}),
        "limitations": limitations,
        "mode": "deepseek",
    }
    result["matched_nodes"] = result["entities"]
    result["matched_edges"] = result["relations"]
    result["keywords"] = []
    return result


def _summarize_node(node: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": node.get("id", ""),
        "name": node.get("name", ""),
        "layer": node.get("layer", ""),
        "entity_type": node.get("entity_type") or node.get("type", ""),
    }


def _summarize_edge(edge: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "source": edge.get("source", ""),
        "target": edge.get("target", ""),
        "relation_type": edge.get("relation_type") or edge.get("type", ""),
    }


def _summarize_evidence(evidence: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": evidence.get("id", ""),
        "title": evidence.get("title", ""),
        "summary": evidence.get("summary", ""),
    }


def _summarize_assessment(assessment: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": assessment.get("id", ""),
        "target_entity_id": assessment.get("target_entity_id", ""),
        "assessment_type": assessment.get("assessment_type") or assessment.get("type", ""),
        "value_level": assessment.get("value_level", ""),
        "score": assessment.get("score", ""),
        "summary": assessment.get("summary", ""),
        "basis": assessment.get("basis", ""),
        "evidence_ids": assessment.get("evidence_ids", []),
        "scope": assessment.get("scope", ""),
        "inherited_from": assessment.get("inherited_from", ""),
    }
