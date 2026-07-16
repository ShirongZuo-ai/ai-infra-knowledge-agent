import re
from typing import Any, Dict, List

from backend.services.search_service import search_graph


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
    "关系",
    "产业链",
    "基建",
}

DOMAIN_TERMS = [
    "AI芯片",
    "GPU",
    "HBM",
    "CPU",
    "DPU",
    "NPU",
    "内存",
    "存储",
    "网络",
    "光模块",
    "液冷",
    "电力",
    "AI服务器",
    "数据中心",
    "智算中心",
    "算力调度",
    "云算力",
    "大模型",
    "AI应用",
    "行业客户",
    "应用场景",
    "政策监管",
    "资本投资",
    "绿色低碳",
    "数据资源",
    "安全合规",
    "利润池",
    "控制点",
    "进入壁垒",
    "风险",
    "市场空间",
    "合作价值",
]

PROFIT_TERMS = {"利润池", "高利润", "赚钱", "毛利", "价值"}
CONTROL_TERMS = {"控制点", "卡点", "壁垒", "进入壁垒", "关键资源"}
RISK_TERMS = {"风险"}

PROFIT_ASSESSMENT_TYPES = {"利润池"}
CONTROL_ASSESSMENT_TYPES = {"控制点强度", "进入壁垒", "国产替代机会", "合作价值"}
RISK_ASSESSMENT_TYPES = {"风险水平"}


def _extract_keywords(question: str) -> List[str]:
    tokens = re.findall(r"[A-Za-z0-9_]+|[\u4e00-\u9fff]{2,}", question)
    keywords = []
    for token in tokens:
        normalized = token.lower()
        if normalized not in STOP_WORDS and len(token) <= 12 and token not in keywords:
            keywords.append(token)

    normalized_question = question.lower()
    compact_question = re.sub(r"\s+", "", normalized_question)
    for term in DOMAIN_TERMS:
        normalized_term = term.lower()
        if (
            normalized_term in normalized_question
            or normalized_term in compact_question
        ) and term not in keywords:
            keywords.append(term)

    return keywords or [question]


def _dedupe_by_id(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    seen = set()
    result = []
    for item in items:
        item_id = item.get("id")
        if item_id not in seen:
            seen.add(item_id)
            result.append(item)
    return result


def _explicit_question_nodes(
    graph: Dict[str, List[Dict[str, Any]]],
    question: str,
) -> List[Dict[str, Any]]:
    compact_question = re.sub(r"\s+", "", question).lower()
    lower_question = question.lower()
    matches = []
    for node in graph.get("nodes", []):
        raw_name = node.get("name") or ""
        compact_name = re.sub(r"\s+", "", raw_name.lower())
        if len(compact_name) >= 2 and compact_name in compact_question:
            matches.append(node)
            continue
        for token in re.findall(r"[A-Za-z0-9][A-Za-z0-9-]{2,}", f"{raw_name} {node.get('id') or ''}"):
            if any(char.isdigit() for char in token) and token.lower() in lower_question:
                matches.append(node)
                break
    return _dedupe_by_id(matches)


def _segment_nodes_for_entities(
    graph: Dict[str, List[Dict[str, Any]]],
    nodes: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    segment_names = set()
    for node in nodes:
        for key in ["node_l3", "segment", "node_l2"]:
            value = node.get(key)
            if value:
                segment_names.add(value)
    return [
        node for node in graph.get("nodes", [])
        if node.get("type") in {"IndustrySegment", "IndustryNode"}
        and (
            node.get("name") in segment_names
            or node.get("segment") in segment_names
            or node.get("node_l2") in segment_names
            or node.get("node_l3") in segment_names
            or node.get("id") in segment_names
        )
    ]


def _has_any_term(question: str, terms: set[str]) -> bool:
    return any(term in question for term in terms)


def _filter_assessments(
    graph: Dict[str, List[Dict[str, Any]]],
    assessment_types: set[str],
    target_node_ids: set[str],
) -> List[Dict[str, Any]]:
    candidates = [
        item
        for item in graph.get("assessments", [])
        if item.get("type") in assessment_types
    ]
    if not target_node_ids:
        return candidates

    scoped = [
        item for item in candidates if item.get("target_entity_id") in target_node_ids
    ]
    return _prefer_specific_subnode_assessments(graph, scoped)


def _prefer_specific_subnode_assessments(
    graph: Dict[str, List[Dict[str, Any]]],
    assessments: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    target_ids = {item.get("target_entity_id") for item in assessments}
    parent_ids_with_children = {
        edge.get("source")
        for edge in graph.get("edges", [])
        if edge.get("relation_type") == "HAS_SUBNODE"
        and edge.get("source") in target_ids
        and edge.get("target") in target_ids
    }
    if not parent_ids_with_children:
        return assessments
    return [
        item for item in assessments
        if item.get("target_entity_id") not in parent_ids_with_children
    ]


def _collect_evidence_for_assessments(
    graph: Dict[str, List[Dict[str, Any]]],
    assessments: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    evidence_by_id = {item["id"]: item for item in graph.get("evidence", [])}
    evidence = []
    for assessment in assessments:
        for evidence_id in assessment.get("evidence_ids", []):
            item = evidence_by_id.get(evidence_id)
            if item:
                evidence.append(item)
    return _dedupe_by_id(evidence)


def _build_industry_boundary(nodes: List[Dict[str, Any]]) -> Dict[str, Any]:
    layers = sorted({node.get("layer") for node in nodes if node.get("layer")})
    segments = sorted({node.get("segment") for node in nodes if node.get("segment")})
    entity_types = sorted({node.get("type") for node in nodes if node.get("type")})
    return {
        "industry": "AI基建",
        "layers": layers,
        "segments": segments,
        "entity_types": entity_types,
    }


def _format_assessment_items(
    items: List[Dict[str, Any]],
    nodes_by_id: Dict[str, Dict[str, Any]],
) -> str:
    summaries = []
    for item in items[:3]:
        target = nodes_by_id.get(item.get("target_entity_id"), {})
        target_name = target.get("name") or item.get("target_entity_id") or "相关环节"
        summaries.append(
            f"{target_name} - {item.get('type', '分析判断')}（{item.get('value_level', '待确认')}）："
            f"{item.get('summary', '').rstrip('。')}"
        )
    return "；".join(summaries)


def answer_question(graph: Dict[str, List[Dict[str, Any]]], question: str) -> Dict[str, Any]:
    keywords = _extract_keywords(question)
    nodes: List[Dict[str, Any]] = []
    edges: List[Dict[str, Any]] = []
    evidence: List[Dict[str, Any]] = []
    assessments: List[Dict[str, Any]] = []
    nodes.extend(_explicit_question_nodes(graph, question))

    for keyword in keywords:
        result = search_graph(graph, keyword)
        nodes.extend(result["nodes"])
        edges.extend(result["edges"])
        evidence.extend(result["evidence"])
        assessments.extend(result.get("assessments", []))

    nodes = _dedupe_by_id(nodes)
    edges = _dedupe_by_id(edges)
    evidence = _dedupe_by_id(evidence)
    assessments = _dedupe_by_id(assessments)
    nodes_by_id = {node["id"]: node for node in graph.get("nodes", [])}
    primary_nodes = nodes[:1]
    inherited_segments = _segment_nodes_for_entities(graph, primary_nodes)
    matched_node_ids = {node["id"] for node in nodes}
    subject_analysis_node_ids = {node["id"] for node in primary_nodes + inherited_segments} or matched_node_ids

    profit_pool: List[Dict[str, Any]] = []
    control_points: List[Dict[str, Any]] = []
    risks: List[Dict[str, Any]] = []

    if _has_any_term(question, PROFIT_TERMS):
        profit_pool = _filter_assessments(graph, PROFIT_ASSESSMENT_TYPES, subject_analysis_node_ids)
    if _has_any_term(question, CONTROL_TERMS):
        control_points = _filter_assessments(graph, CONTROL_ASSESSMENT_TYPES, matched_node_ids)
    if _has_any_term(question, RISK_TERMS):
        risks = _filter_assessments(graph, RISK_ASSESSMENT_TYPES, matched_node_ids)

    assessments = _dedupe_by_id(assessments + profit_pool + control_points + risks)
    evidence = _dedupe_by_id(evidence + _collect_evidence_for_assessments(graph, assessments))

    if not nodes and not edges and not evidence and not assessments:
        answer = (
            "当前知识图谱中没有找到和该问题直接相关的节点、关系、证据或分析判断。"
            "建议先补充相关企业、产品、产业环节和资料来源。"
        )
    else:
        node_profiles = []
        for node in nodes[:5]:
            layer = node.get("layer") or "未标注层级"
            segment = node.get("segment") or "未标注环节"
            node_profiles.append(f"{node.get('name', node.get('id', ''))}（{layer}，{segment}）")

        edge_summaries = "；".join(
            (edge.get("summary") or edge.get("description") or "").rstrip("。")
            for edge in edges[:3]
        )
        assessment_summaries = "；".join(
            f"{item.get('type', '分析判断')}：{item.get('summary', '').rstrip('。')}"
            for item in assessments[:3]
        )
        profit_summaries = _format_assessment_items(profit_pool, nodes_by_id)
        control_summaries = _format_assessment_items(control_points, nodes_by_id)
        risk_summaries = _format_assessment_items(risks, nodes_by_id)
        evidence_titles = "；".join(item.get("title", "") for item in evidence[:3])

        parts = ["基于当前 AI 基建产业链知识图谱，可以形成以下初步判断："]
        if node_profiles:
            parts.append(f"产业链定位：{ '、'.join(node_profiles) }。")
        if edge_summaries:
            parts.append(f"图谱中的关系线索显示：{edge_summaries}。")
        if assessment_summaries:
            parts.append(f"分析判断：{assessment_summaries}。")
        if profit_summaries:
            parts.append(f"利润池线索：{profit_summaries}。")
        if control_summaries:
            parts.append(f"控制点与壁垒线索：{control_summaries}。")
        if risk_summaries:
            parts.append(f"风险线索：{risk_summaries}。")
        if evidence_titles:
            parts.append(f"可参考的证据来源包括：{evidence_titles}。")
        parts.append(
            "由于第一版 /api/ask 暂未接入真实大模型，以上回答来自关键词匹配和结构化图谱数据，适合用于第一周网页 Demo 展示。"
        )
        answer = "\n".join(parts)

    result = {
        "question": question,
        "keywords": keywords,
        "answer": answer,
        "matched_nodes": nodes,
        "matched_edges": edges,
        "evidence": evidence,
        "industry_boundary": _build_industry_boundary(nodes),
        "assessments": assessments,
        "profit_pool": profit_pool,
        "control_points": control_points,
        "risks": risks,
        "limitations": "当前 /api/ask 是规则版问答，未接入真实大模型；回答来自关键词匹配、图谱关系和 assessments 分析判断。",
    }
    if assessments:
        result["matched_assessments"] = assessments
    return result
