import argparse
import csv
import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
DEFAULT_OUTPUT = PROJECT_ROOT / "backend" / "data" / "graph.generated.json"
BACKEND_GRAPH = PROJECT_ROOT / "backend" / "data" / "graph.json"

LAYER_MAP = {
    "基础层": "上游基础层",
    "设施层": "中游设施层",
    "服务层": "下游服务层",
    "支撑生态层": "支撑生态层",
}

ENTITY_TYPE_MAP = {
    "企业": "Company",
    "技术": "Technology",
    "产品": "Product",
}


class ConversionError(Exception):
    pass


def read_csv(path):
    if not path.exists():
        raise ConversionError(f"CSV file not found: {path}")

    with path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        rows = list(reader)

    return reader.fieldnames or [], rows


def split_ids(value):
    if value is None:
        return []
    return [item.strip() for item in value.split(";") if item.strip()]


def to_int_or_original(value):
    text = (value or "").strip()
    if not text:
        return ""
    try:
        return int(text)
    except ValueError:
        return text


def require_unique(rows, id_field, label):
    seen = {}
    duplicates = []

    for row_number, row in enumerate(rows, start=2):
        item_id = (row.get(id_field) or "").strip()
        if not item_id:
            raise ConversionError(f"{label} row {row_number} has empty {id_field}")
        if item_id in seen:
            duplicates.append((item_id, seen[item_id], row_number))
        else:
            seen[item_id] = row_number

    if duplicates:
        detail = "; ".join(
            f"{item_id} at rows {first_row} and {second_row}"
            for item_id, first_row, second_row in duplicates[:10]
        )
        raise ConversionError(f"Duplicate {id_field} in {label}: {detail}")


def warn_empty_evidence_ids(rows, id_field, label, warnings):
    empty_rows = [
        (row_number, row.get(id_field, ""))
        for row_number, row in enumerate(rows, start=2)
        if not split_ids(row.get("evidence_ids", ""))
    ]

    if empty_rows:
        sample = ", ".join(f"row {row_number} ({item_id})" for row_number, item_id in empty_rows[:5])
        warnings.append(
            f"{label}: {len(empty_rows)} rows have empty evidence_ids. Examples: {sample}"
        )


def validate_relation_refs(relations, entity_ids):
    errors = []
    for row_number, row in enumerate(relations, start=2):
        relation_id = (row.get("relation_id") or "").strip()
        source = (row.get("source_entity_id") or "").strip()
        target = (row.get("target_entity_id") or "").strip()

        if source not in entity_ids:
            errors.append(f"relation {relation_id} row {row_number}: source_entity_id {source} not found")
        if target not in entity_ids:
            errors.append(f"relation {relation_id} row {row_number}: target_entity_id {target} not found")

    if errors:
        raise ConversionError("Invalid relation entity references:\n" + "\n".join(errors[:30]))


def validate_evidence_refs(rows, id_field, label, evidence_ids):
    errors = []
    for row_number, row in enumerate(rows, start=2):
        item_id = (row.get(id_field) or "").strip()
        for evidence_id in split_ids(row.get("evidence_ids", "")):
            if evidence_id not in evidence_ids:
                errors.append(
                    f"{label} {item_id} row {row_number}: evidence_id {evidence_id} not found"
                )

    if errors:
        raise ConversionError("Invalid evidence references:\n" + "\n".join(errors[:30]))


def convert_entities(rows, normalize_layer, normalize_entity_type):
    nodes = []
    for row in rows:
        layer = (row.get("layer") or "").strip()
        entity_type = (row.get("entity_type") or "").strip()

        if normalize_layer:
            layer = LAYER_MAP.get(layer, layer)
        if normalize_entity_type:
            entity_type = ENTITY_TYPE_MAP.get(entity_type, entity_type)

        summary = (row.get("summary") or "").strip()

        nodes.append(
            {
                "id": (row.get("entity_id") or "").strip(),
                "name": (row.get("name") or "").strip(),
                "type": entity_type,
                "industry": (row.get("industry") or "").strip(),
                "layer": layer,
                "segment": (row.get("segment") or "").strip(),
                "summary": summary,
                "description": summary,
                "evidence_ids": split_ids(row.get("evidence_ids", "")),
            }
        )
    return nodes


def convert_relations(rows):
    edges = []
    for row in rows:
        summary = (row.get("summary") or "").strip()

        edges.append(
            {
                "id": (row.get("relation_id") or "").strip(),
                "source": (row.get("source_entity_id") or "").strip(),
                "target": (row.get("target_entity_id") or "").strip(),
                "type": (row.get("relation_type") or "").strip(),
                "name": (row.get("relation_name_cn") or "").strip(),
                "summary": summary,
                "description": summary,
                "confidence": to_int_or_original(row.get("confidence", "")),
                "evidence_ids": split_ids(row.get("evidence_ids", "")),
            }
        )
    return edges


def convert_evidence(rows):
    evidence = []
    for row in rows:
        summary = (row.get("quote_or_summary") or "").strip()

        evidence.append(
            {
                "id": (row.get("evidence_id") or "").strip(),
                "title": (row.get("title") or "").strip(),
                "source_type": (row.get("source_type") or "").strip(),
                "source_org": (row.get("source_org") or "").strip(),
                "publish_date": (row.get("publish_date") or "").strip(),
                "url_or_page": (row.get("url_or_page") or "").strip(),
                "summary": summary,
                "description": summary,
                "related_node_ids": split_ids(row.get("related_entity_ids", "")),
                "evidence_target": (row.get("evidence_target") or "").strip(),
                "credibility_score": to_int_or_original(row.get("credibility_score", "")),
            }
        )
    return evidence


def convert(args):
    warnings = []

    _, entities = read_csv(DATA_DIR / "entities.csv")
    _, relations = read_csv(DATA_DIR / "relations.csv")
    _, evidence_rows = read_csv(DATA_DIR / "evidence.csv")

    require_unique(entities, "entity_id", "entities.csv")
    require_unique(relations, "relation_id", "relations.csv")
    require_unique(evidence_rows, "evidence_id", "evidence.csv")

    if not evidence_rows:
        warnings.append("evidence.csv has header only or no data rows.")

    entity_ids = {(row.get("entity_id") or "").strip() for row in entities}
    evidence_ids = {(row.get("evidence_id") or "").strip() for row in evidence_rows}

    validate_relation_refs(relations, entity_ids)
    validate_evidence_refs(entities, "entity_id", "entities.csv", evidence_ids)
    validate_evidence_refs(relations, "relation_id", "relations.csv", evidence_ids)

    warn_empty_evidence_ids(entities, "entity_id", "entities.csv", warnings)
    warn_empty_evidence_ids(relations, "relation_id", "relations.csv", warnings)

    graph = {
        "nodes": convert_entities(entities, args.normalize_layer, args.normalize_entity_type),
        "edges": convert_relations(relations),
        "evidence": convert_evidence(evidence_rows),
    }

    output_path = args.output.resolve()
    if output_path == BACKEND_GRAPH and not args.overwrite_graph:
        raise ConversionError(
            "Refusing to overwrite backend/data/graph.json without --overwrite-graph"
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as file:
        json.dump(graph, file, ensure_ascii=False, indent=2)
        file.write("\n")

    print(f"Output: {output_path}")
    print(f"nodes: {len(graph['nodes'])}")
    print(f"edges: {len(graph['edges'])}")
    print(f"evidence: {len(graph['evidence'])}")
    print(f"warnings: {len(warnings)}")
    for warning in warnings:
        print(f"WARNING: {warning}")


def parse_args():
    parser = argparse.ArgumentParser(
        description="Convert data/*.csv files into backend graph JSON."
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output JSON path. Default: backend/data/graph.generated.json",
    )
    parser.add_argument(
        "--overwrite-graph",
        action="store_true",
        help="Allow overwriting backend/data/graph.json when --output points to it.",
    )
    parser.add_argument(
        "--normalize-layer",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Normalize layer values such as 基础层 -> 上游基础层. Default: true.",
    )
    parser.add_argument(
        "--normalize-entity-type",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Normalize entity_type values such as 企业 -> Company. Default: true.",
    )
    return parser.parse_args()


def main():
    try:
        convert(parse_args())
    except ConversionError as error:
        print(f"ERROR: {error}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
