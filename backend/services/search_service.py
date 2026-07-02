from typing import Any, Dict, List


def _contains_keyword(values: List[Any], keyword: str) -> bool:
    normalized_keyword = keyword.strip().lower()
    if not normalized_keyword:
        return False

    return any(normalized_keyword in str(value).lower() for value in values if value is not None)


def search_graph(graph: Dict[str, List[Dict[str, Any]]], query: str) -> Dict[str, Any]:
    keyword = query.strip()
    if not keyword:
        result = {"query": query, "nodes": [], "edges": [], "evidence": []}
        if "assessments" in graph:
            result["assessments"] = []
        return result

    nodes = [
        node
        for node in graph["nodes"]
        if _contains_keyword(
            [
                node.get("name"),
                node.get("type"),
                node.get("layer"),
                node.get("segment"),
                node.get("summary"),
                node.get("description"),
            ],
            keyword,
        )
    ]

    edges = [
        edge
        for edge in graph["edges"]
        if _contains_keyword(
            [
                edge.get("name"),
                edge.get("type"),
                edge.get("summary"),
                edge.get("description"),
            ],
            keyword,
        )
    ]

    evidence = [
        item
        for item in graph["evidence"]
        if _contains_keyword([item.get("title"), item.get("summary"), item.get("description")], keyword)
    ]

    assessments = [
        item
        for item in graph.get("assessments", [])
        if _contains_keyword(
            [
                item.get("target_entity_id"),
                item.get("type"),
                item.get("value_level"),
                item.get("summary"),
                item.get("basis"),
            ],
            keyword,
        )
    ]

    matched_node_ids = {node["id"] for node in nodes}
    matched_evidence_ids = {item["id"] for item in evidence}

    for edge in graph["edges"]:
        if edge["source"] in matched_node_ids or edge["target"] in matched_node_ids:
            if edge not in edges:
                edges.append(edge)
            matched_evidence_ids.update(edge.get("evidence_ids", []))

    for node in nodes:
        matched_evidence_ids.update(node.get("evidence_ids", []))

    for assessment in graph.get("assessments", []):
        if assessment.get("target_entity_id") in matched_node_ids:
            if assessment not in assessments:
                assessments.append(assessment)
            matched_evidence_ids.update(assessment.get("evidence_ids", []))

    for assessment in assessments:
        matched_evidence_ids.update(assessment.get("evidence_ids", []))

    for item in graph["evidence"]:
        if item["id"] in matched_evidence_ids and item not in evidence:
            evidence.append(item)

    result = {
        "query": query,
        "nodes": nodes,
        "edges": edges,
        "evidence": evidence,
    }
    if "assessments" in graph:
        result["assessments"] = assessments
    return result
