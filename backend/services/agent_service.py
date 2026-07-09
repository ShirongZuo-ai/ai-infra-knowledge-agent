import re
from typing import Any, Dict, List, Set

from backend.services.llm_client import generate_structured_answer, is_llm_configured
from backend.services.search_service import search_graph


ANSWER_TYPES = {
    "industry_structure": "industry_structure",
    "position": "entity_positioning",
    "relation": "relation_query",
    "evidence": "evidence_query",
    "profit": "profit_pool_analysis",
    "control": "control_point_analysis",
    "risk": "risk_analysis",
}

DOMAIN_TERMS = [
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

PROFIT_TERMS = {"利润池", "高利润", "赚钱", "毛利", "价值"}
CONTROL_TERMS = {"控制点", "卡点", "壁垒", "进入壁垒", "关键资源"}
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

PROFIT_ASSESSMENT_TYPES = {"利润池", "价值作用", "市场空间"}
CONTROL_ASSESSMENT_TYPES = {"控制点强度", "进入壁垒", "国产替代机会", "合作价值"}
RISK_ASSESSMENT_TYPES = {"风险水平"}


def rule_agent_answer(graph: Dict[str, List[Dict[str, Any]]], question: str) -> Dict[str, Any]:
    answer_type = _classify_question(question)
    if answer_type == ANSWER_TYPES["industry_structure"]:
        return _industry_structure_answer(graph, question)

    keywords = _extract_keywords(question)
    nodes: List[Dict[str, Any]] = []
    relations: List[Dict[str, Any]] = []
    evidence: List[Dict[str, Any]] = []
    assessments: List[Dict[str, Any]] = []

    for keyword in keywords:
        result = search_graph(graph, keyword)
        nodes.extend(result.get("nodes", []))
        relations.extend(result.get("edges", []))
        evidence.extend(result.get("evidence", []))
        assessments.extend(result.get("assessments", []))

    nodes = _dedupe_by_id(nodes)
    relations = _dedupe_by_id(relations)
    evidence = _dedupe_by_id(evidence)
    assessments = _dedupe_by_id(assessments)

    node_ids = {node["id"] for node in nodes}
    related_relations = _related_relations(graph, node_ids)
    relations = _dedupe_by_id(relations + related_relations)

    profit_pool = _select_assessments(graph, PROFIT_ASSESSMENT_TYPES, node_ids)
    control_points = _select_assessments(graph, CONTROL_ASSESSMENT_TYPES, node_ids)
    risks = _select_assessments(graph, RISK_ASSESSMENT_TYPES, node_ids)

    if answer_type == ANSWER_TYPES["profit"]:
        assessments = _dedupe_by_id(assessments + profit_pool)
    elif answer_type == ANSWER_TYPES["control"]:
        assessments = _dedupe_by_id(assessments + control_points)
    elif answer_type == ANSWER_TYPES["risk"]:
        assessments = _dedupe_by_id(assessments + risks)
    else:
        scoped_assessments = [
            item for item in graph.get("assessments", [])
            if item.get("target_entity_id") in node_ids
        ]
        assessments = _dedupe_by_id(assessments + scoped_assessments)

    evidence = _dedupe_by_id(
        evidence
        + _evidence_for_nodes(graph, nodes)
        + _evidence_for_relations(graph, relations)
        + _evidence_for_assessments(graph, assessments)
    )

    nodes = _dedupe_by_id(nodes + _nodes_for_assessments(graph, assessments))
    entities = _expand_entities_from_relations(graph, nodes, relations)
    answer = _build_answer(answer_type, entities, relations, assessments, profit_pool, control_points, risks)

    return {
        "question": question,
        "answer_type": answer_type,
        "answer": answer,
        "industry_boundary": _build_industry_boundary(entities),
        "entities": entities,
        "relations": relations,
        "evidence": evidence,
        "assessments": assessments,
        "profit_pool": profit_pool if answer_type == ANSWER_TYPES["profit"] else [],
        "control_points": control_points if answer_type == ANSWER_TYPES["control"] else [],
        "risks": risks if answer_type == ANSWER_TYPES["risk"] else [],
        "limitations": _build_limitations(),
    }


def deepseek_agent_answer(graph: Dict[str, List[Dict[str, Any]]], question: str) -> Dict[str, Any]:
    rule_result = rule_agent_answer(graph, question)
    llm_context = _build_llm_context(rule_result)
    llm_result = generate_structured_answer(question, llm_context)
    return _merge_deepseek_result(rule_result, llm_result)


def _classify_question(question: str) -> str:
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


def _select_assessments(
    graph: Dict[str, List[Dict[str, Any]]],
    assessment_types: Set[str],
    node_ids: Set[str],
) -> List[Dict[str, Any]]:
    candidates = [
        item for item in graph.get("assessments", [])
        if item.get("type") in assessment_types
    ]
    if not node_ids:
        return candidates
    scoped = [item for item in candidates if item.get("target_entity_id") in node_ids]
    return scoped or candidates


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
    risks: List[Dict[str, Any]],
) -> str:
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


def _build_llm_context(rule_result: Dict[str, Any]) -> Dict[str, Any]:
    entities = rule_result.get("matched_nodes") or rule_result.get("entities", [])
    relations = rule_result.get("matched_edges") or rule_result.get("relations", [])
    return {
        "question": rule_result.get("question", ""),
        "answer_type": rule_result.get("answer_type", ""),
        "industry_boundary": rule_result.get("industry_boundary", {}),
        "nodes": [_summarize_node(item) for item in entities[:5]],
        "edges": [_summarize_edge(item) for item in relations[:8]],
        "evidence": [_summarize_evidence(item) for item in rule_result.get("evidence", [])[:8]],
        "assessments": [_summarize_assessment(item) for item in rule_result.get("assessments", [])[:5]],
        "profit_pool": [_summarize_assessment(item) for item in rule_result.get("profit_pool", [])[:3]],
        "control_points": [_summarize_assessment(item) for item in rule_result.get("control_points", [])[:3]],
        "risks": [_summarize_assessment(item) for item in rule_result.get("risks", [])[:3]],
        "context_policy": "只基于本上下文回答；不能编造上下文中不存在的实体、关系、证据或分析判断。",
        "limitations": rule_result.get("limitations", ""),
    }


def _merge_deepseek_result(
    rule_result: Dict[str, Any],
    llm_result: Dict[str, Any],
) -> Dict[str, Any]:
    limitations = str(llm_result.get("limitations") or rule_result.get("limitations") or "")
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
        "profit_pool": _ensure_list(llm_result.get("profit_pool")),
        "control_points": _ensure_list(llm_result.get("control_points")),
        "risks": _ensure_list(llm_result.get("risks")),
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
        "target_entity_id": assessment.get("target_entity_id", ""),
        "assessment_type": assessment.get("assessment_type") or assessment.get("type", ""),
        "summary": assessment.get("summary", ""),
    }


def _ensure_list(value: Any) -> List[Any]:
    return value if isinstance(value, list) else []
