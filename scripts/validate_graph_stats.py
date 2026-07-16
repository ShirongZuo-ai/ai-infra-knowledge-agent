import argparse
import csv
import json
import sys
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
GRAPH_PATH = PROJECT_ROOT / "backend" / "data" / "graph.json"


def read_csv_rows(path: Path) -> List[Dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def load_json(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def ids(rows: Iterable[Dict[str, Any]], key: str) -> List[str]:
    return [str(row.get(key, "")).strip() for row in rows]


def find_duplicates(values: Iterable[str]) -> List[str]:
    counts = Counter(values)
    return sorted(value for value, count in counts.items() if count > 1)


def relation_key(row: Dict[str, Any]) -> Tuple[str, str, str]:
    return (
        str(row.get("source") or row.get("source_entity_id") or "").strip(),
        str(row.get("target") or row.get("target_entity_id") or "").strip(),
        str(row.get("type") or row.get("relation_type") or "").strip(),
    )


def count_duplicate_relation_triples(edges: Iterable[Dict[str, Any]]) -> int:
    counts = Counter(relation_key(edge) for edge in edges)
    return sum(1 for count in counts.values() if count > 1)


def fetch_api_graph(api_url: str) -> Dict[str, Any]:
    with urllib.request.urlopen(api_url.rstrip("/") + "/api/graph", timeout=10) as response:
        return json.loads(response.read().decode("utf-8"))


def validate_graph(graph: Dict[str, Any], api_graph: Optional[Dict[str, Any]] = None) -> List[str]:
    errors: List[str] = []

    entity_rows = read_csv_rows(DATA_DIR / "entities.csv")
    relation_rows = read_csv_rows(DATA_DIR / "relations.csv")
    evidence_rows = read_csv_rows(DATA_DIR / "evidence.csv")

    entity_ids = set(ids(entity_rows, "entity_id"))
    valid_relation_rows = [
        row
        for row in relation_rows
        if row.get("source_entity_id", "").strip() in entity_ids
        and row.get("target_entity_id", "").strip() in entity_ids
    ]
    valid_relation_ids = set(ids(valid_relation_rows, "relation_id"))

    nodes = graph.get("nodes", [])
    edges = graph.get("edges", [])
    evidence = graph.get("evidence", [])
    layers = {str(node.get("layer", "")).strip() for node in nodes if str(node.get("layer", "")).strip()}
    node_ids = set(ids(nodes, "id"))
    edge_ids = set(ids(edges, "id"))

    duplicate_node_ids = find_duplicates(ids(nodes, "id"))
    duplicate_edge_ids = find_duplicates(ids(edges, "id"))
    duplicate_evidence_ids = find_duplicates(ids(evidence, "id"))
    duplicate_csv_relation_ids = find_duplicates(ids(relation_rows, "relation_id"))
    missing_sources = [edge.get("id") for edge in edges if edge.get("source") not in node_ids]
    missing_targets = [edge.get("id") for edge in edges if edge.get("target") not in node_ids]
    duplicate_triple_groups = count_duplicate_relation_triples(edges)

    checks = [
        (len(nodes) == len(entity_rows), f"nodes graph={len(nodes)} csv={len(entity_rows)}"),
        (len(edges) == len(valid_relation_rows), f"edges graph={len(edges)} valid_csv={len(valid_relation_rows)}"),
        (len(evidence) == len(evidence_rows), f"evidence graph={len(evidence)} csv={len(evidence_rows)}"),
        (len(layers) == 4, f"layers graph={len(layers)} expected=4"),
        (not duplicate_node_ids, f"duplicate node ids: {duplicate_node_ids[:10]}"),
        (not duplicate_edge_ids, f"duplicate edge ids: {duplicate_edge_ids[:10]}"),
        (not duplicate_evidence_ids, f"duplicate evidence ids: {duplicate_evidence_ids[:10]}"),
        (not duplicate_csv_relation_ids, f"duplicate CSV relation ids: {duplicate_csv_relation_ids[:10]}"),
        (not missing_sources, f"edges with missing source: {missing_sources[:10]}"),
        (not missing_targets, f"edges with missing target: {missing_targets[:10]}"),
        (
            edge_ids == valid_relation_ids,
            f"graph edge IDs differ from endpoint-valid CSV relation IDs: missing={sorted(valid_relation_ids - edge_ids)[:10]} extra={sorted(edge_ids - valid_relation_ids)[:10]}",
        ),
    ]

    for ok, message in checks:
        if not ok:
            errors.append(message)

    print(f"CSV 节点数：{len(entity_rows)}")
    print(f"CSV 原始关系数：{len(relation_rows)}")
    print(f"CSV 端点合法关系数：{len(valid_relation_rows)}")
    print(f"CSV 悬空关系数：{len(relation_rows) - len(valid_relation_rows)}")
    print(f"CSV 证据数：{len(evidence_rows)}")
    print(f"graph.json 节点数：{len(nodes)}")
    print(f"graph.json 关系数：{len(edges)}")
    print(f"graph.json 证据数：{len(evidence)}")
    print(f"graph.json 层级数：{len(layers)}")
    print(
        "同 source/target/relation_type 的独立关系组："
        f"{duplicate_triple_groups}（按 relation_id 保留正式 CSV 记录）"
    )

    if api_graph is not None:
        api_counts = (
            len(api_graph.get("nodes", [])),
            len(api_graph.get("edges", [])),
            len(api_graph.get("evidence", [])),
            len({node.get("layer") for node in api_graph.get("nodes", []) if node.get("layer")}),
        )
        file_counts = (len(nodes), len(edges), len(evidence), len(layers))
        print(f"API 节点数：{api_counts[0]}")
        print(f"API 关系数：{api_counts[1]}")
        print(f"API 证据数：{api_counts[2]}")
        print(f"API 层级数：{api_counts[3]}")
        if api_counts != file_counts:
            errors.append(f"API counts {api_counts} do not match graph.json counts {file_counts}")

    return errors


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="校验 CSV、graph.json 和可选 API 的图谱统计一致性。")
    parser.add_argument("--graph", type=Path, default=GRAPH_PATH, help="graph.json 路径")
    parser.add_argument("--api-url", help="可选，后端根地址，例如 http://127.0.0.1:8000")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    graph = load_json(args.graph)
    api_graph = fetch_api_graph(args.api_url) if args.api_url else None
    errors = validate_graph(graph, api_graph)
    if errors:
        for error in errors:
            print(f"错误：{error}", file=sys.stderr)
        return 1
    print("统计校验通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
