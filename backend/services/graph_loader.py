import json
from pathlib import Path
from typing import Any, Dict, List


GRAPH_PATH = Path(__file__).resolve().parents[1] / "data" / "graph.json"


def _as_list(value: Any) -> List[str]:
    if value is None or value == "":
        return []
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str):
        return [item.strip() for item in value.split(";") if item.strip()]
    return [str(value).strip()]


def _text(value: Any) -> str:
    return "" if value is None else str(value)


def _normalize_node(node: Dict[str, Any]) -> Dict[str, Any]:
    normalized = dict(node)
    normalized["id"] = _text(node.get("id") or node.get("node_id") or node.get("entity_id"))
    normalized["name"] = _text(node.get("name"))
    normalized["type"] = _text(node.get("type") or node.get("entity_type"))
    normalized["layer"] = _text(node.get("layer"))
    normalized["segment"] = _text(node.get("segment"))
    normalized["summary"] = _text(node.get("summary") or node.get("description"))
    normalized["description"] = _text(node.get("description") or node.get("summary"))
    normalized["evidence_ids"] = _as_list(node.get("evidence_ids") or node.get("evidence_id"))
    return normalized


def _normalize_edge(edge: Dict[str, Any]) -> Dict[str, Any]:
    normalized = dict(edge)
    normalized["id"] = _text(edge.get("id") or edge.get("edge_id") or edge.get("relation_id"))
    normalized["source"] = _text(edge.get("source") or edge.get("source_id") or edge.get("source_entity_id"))
    normalized["target"] = _text(edge.get("target") or edge.get("target_id") or edge.get("target_entity_id"))
    normalized["type"] = _text(edge.get("type") or edge.get("relation_type"))
    normalized["name"] = _text(edge.get("name") or edge.get("relation_name_cn"))
    normalized["summary"] = _text(edge.get("summary") or edge.get("description"))
    normalized["description"] = _text(edge.get("description") or edge.get("summary"))
    normalized["evidence_ids"] = _as_list(edge.get("evidence_ids") or edge.get("evidence_id"))
    return normalized


def _normalize_evidence(item: Dict[str, Any]) -> Dict[str, Any]:
    normalized = dict(item)
    normalized["id"] = _text(item.get("id") or item.get("evidence_id"))
    normalized["title"] = _text(item.get("title"))
    normalized["source_type"] = _text(item.get("source_type"))
    normalized["source_org"] = _text(item.get("source_org"))
    normalized["summary"] = _text(
        item.get("summary") or item.get("description") or item.get("quote_or_summary")
    )
    normalized["description"] = _text(item.get("description") or item.get("summary") or item.get("quote_or_summary"))
    normalized["related_node_ids"] = _as_list(
        item.get("related_node_ids")
        or item.get("related_entity_ids")
        or item.get("node_ids")
        or item.get("entity_ids")
    )
    return normalized


def _normalize_assessment(item: Dict[str, Any]) -> Dict[str, Any]:
    normalized = dict(item)
    normalized["id"] = _text(item.get("id") or item.get("assessment_id"))
    normalized["target_entity_id"] = _text(item.get("target_entity_id") or item.get("target"))
    normalized["type"] = _text(item.get("type") or item.get("assessment_type"))
    normalized["value_level"] = _text(item.get("value_level"))
    normalized["score"] = item.get("score", "")
    normalized["summary"] = _text(item.get("summary"))
    normalized["basis"] = _text(item.get("basis"))
    normalized["evidence_ids"] = _as_list(item.get("evidence_ids") or item.get("evidence_id"))
    return normalized


def load_graph() -> Dict[str, List[Dict[str, Any]]]:
    if not GRAPH_PATH.exists() or GRAPH_PATH.stat().st_size == 0:
        return {"nodes": [], "edges": [], "evidence": []}

    with GRAPH_PATH.open("r", encoding="utf-8") as file:
        raw_graph = json.load(file)

    nodes = raw_graph.get("nodes") or raw_graph.get("entities") or []
    edges = raw_graph.get("edges") or raw_graph.get("relations") or []
    evidence = raw_graph.get("evidence") or []

    graph = {
        "nodes": [_normalize_node(node) for node in nodes],
        "edges": [_normalize_edge(edge) for edge in edges],
        "evidence": [_normalize_evidence(item) for item in evidence],
    }
    if "assessments" in raw_graph:
        graph["assessments"] = [
            _normalize_assessment(item) for item in raw_graph.get("assessments", [])
        ]
    return graph


def get_node_detail(node_id: str) -> Dict[str, Any]:
    graph = load_graph()
    nodes_by_id = {node["id"]: node for node in graph["nodes"]}
    evidence_by_id = {item["id"]: item for item in graph["evidence"]}

    node = nodes_by_id.get(node_id)
    if not node:
        return {}

    related_edges = [
        edge for edge in graph["edges"] if edge["source"] == node_id or edge["target"] == node_id
    ]

    upstream_nodes = [
        nodes_by_id[edge["source"]]
        for edge in related_edges
        if edge["target"] == node_id and edge["source"] in nodes_by_id
    ]
    downstream_nodes = [
        nodes_by_id[edge["target"]]
        for edge in related_edges
        if edge["source"] == node_id and edge["target"] in nodes_by_id
    ]

    evidence_ids = set(node.get("evidence_ids", []))
    for edge in related_edges:
        evidence_ids.update(edge.get("evidence_ids", []))

    evidence_ids.update(
        item["id"] for item in graph["evidence"] if node_id in item.get("related_node_ids", [])
    )
    assessments = [
        assessment
        for assessment in graph.get("assessments", [])
        if assessment["target_entity_id"] == node_id
    ]
    for assessment in assessments:
        evidence_ids.update(assessment.get("evidence_ids", []))

    detail = {
        "node": node,
        "related_edges": related_edges,
        "upstream_nodes": upstream_nodes,
        "downstream_nodes": downstream_nodes,
        "evidence": [evidence_by_id[item_id] for item_id in evidence_ids if item_id in evidence_by_id],
    }
    if assessments:
        detail["assessments"] = assessments
    return detail
