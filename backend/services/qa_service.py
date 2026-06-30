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


def _extract_keywords(question: str) -> List[str]:
    tokens = re.findall(r"[A-Za-z0-9_]+|[\u4e00-\u9fff]{2,}", question)
    keywords = []
    for token in tokens:
        normalized = token.lower()
        if normalized not in STOP_WORDS and len(token) <= 12 and token not in keywords:
            keywords.append(token)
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


def answer_question(graph: Dict[str, List[Dict[str, Any]]], question: str) -> Dict[str, Any]:
    keywords = _extract_keywords(question)
    nodes: List[Dict[str, Any]] = []
    edges: List[Dict[str, Any]] = []
    evidence: List[Dict[str, Any]] = []

    for keyword in keywords:
        result = search_graph(graph, keyword)
        nodes.extend(result["nodes"])
        edges.extend(result["edges"])
        evidence.extend(result["evidence"])

    nodes = _dedupe_by_id(nodes)
    edges = _dedupe_by_id(edges)
    evidence = _dedupe_by_id(evidence)

    if not nodes and not edges and not evidence:
        answer = (
            "当前知识图谱中没有找到和该问题直接相关的节点、关系或证据。"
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
        evidence_titles = "；".join(item.get("title", "") for item in evidence[:3])

        parts = ["基于当前 AI 基建产业链知识图谱，可以形成以下初步判断："]
        if node_profiles:
            parts.append(f"产业链定位：{ '、'.join(node_profiles) }。")
        if edge_summaries:
            parts.append(f"图谱中的关系线索显示：{edge_summaries}。")
        if evidence_titles:
            parts.append(f"可参考的证据来源包括：{evidence_titles}。")
        parts.append(
            "由于第一版 /api/ask 暂未接入真实大模型，以上回答来自关键词匹配和结构化图谱数据，适合用于第一周网页 Demo 展示。"
        )
        answer = "\n".join(parts)

    return {
        "question": question,
        "keywords": keywords,
        "answer": answer,
        "matched_nodes": nodes,
        "matched_edges": edges,
        "evidence": evidence,
    }
