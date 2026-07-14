import argparse
import csv
import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
BACKEND_GRAPH = PROJECT_ROOT / "backend" / "data" / "graph.json"
DEFAULT_OUTPUT = BACKEND_GRAPH
ASSESSMENT_CSV_CANDIDATES = ["assessments.csv", "assessments_generated.csv"]

LAYER_MAP = {
    "基础层": "上游基础层",
    "设施层": "中游设施层",
    "服务层": "下游服务层",
    "支撑生态层": "支撑生态层",
}

ENTITY_TYPE_MAP = {
    "企业": "Company",
    "技术": "Technology",
    "产品": "ProductService",
}

REQUIRED_FIELDS = {
    "entities.csv": [
        "entity_id",
        "name",
        "entity_type",
        "industry",
        "layer",
        # v3 主链路:segment 拆成 node_l1/l2/l3 三级(层→L1→L2→L3→产品→企业)。
        "node_l1",
        "node_l2",
        "node_l3",
        "summary",
        "evidence_ids",
    ],
    "relations.csv": [
        "relation_id",
        "source_entity_id",
        "target_entity_id",
        "relation_type",
        "relation_name_cn",
        "summary",
        "confidence",
        "evidence_ids",
    ],
    "evidence.csv": [
        "evidence_id",
        "title",
        "source_type",
        "source_org",
        "publish_date",
        # v3 schema 用 url;旧数据是 url_or_page,读取时两者兼容。
        "url",
        "quote_or_summary",
        "related_entity_ids",
        "evidence_target",
        "credibility_score",
    ],
    "assessments.csv": [
        "assessment_id",
        "target_entity_id",
        "assessment_type",
        "value_level",
        "score",
        "summary",
        "basis",
        "evidence_ids",
    ],
}


class ConversionError(Exception):
    pass


def read_csv(path):
    if not path.exists():
        raise ConversionError(f"CSV 文件不存在：{path}")

    with path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        rows = list(reader)

    return reader.fieldnames or [], rows


def read_assessments_csv():
    for filename in ASSESSMENT_CSV_CANDIDATES:
        path = DATA_DIR / filename
        if path.exists():
            return filename, *read_csv(path)
    raise ConversionError(
        "CSV 文件不存在："
        + " 或 ".join(str(DATA_DIR / filename) for filename in ASSESSMENT_CSV_CANDIDATES)
    )


def split_ids(value):
    if value is None:
        return []
    return [item.strip() for item in value.split(";") if item.strip()]


def to_int_or_original(value):
    text = (value or "").strip()
    if not text:
        return None
    try:
        return int(text)
    except ValueError:
        return text


def validate_fields(fieldnames, label):
    required = REQUIRED_FIELDS[label]
    missing = [field for field in required if field not in fieldnames]
    if missing:
        raise ConversionError(f"{label} 缺少必要字段：{', '.join(missing)}")


def require_unique(rows, id_field, label):
    seen = {}
    duplicates = []

    for row_number, row in enumerate(rows, start=2):
        item_id = (row.get(id_field) or "").strip()
        if not item_id:
            raise ConversionError(f"{label} 第 {row_number} 行的 {id_field} 为空")
        if item_id in seen:
            duplicates.append((item_id, seen[item_id], row_number))
        else:
            seen[item_id] = row_number

    if duplicates:
        detail = "; ".join(
            f"{item_id} 出现在第 {first_row} 行和第 {second_row} 行"
            for item_id, first_row, second_row in duplicates[:10]
        )
        raise ConversionError(f"{label} 中的 {id_field} 重复：{detail}")


def warn_empty_evidence_ids(rows, id_field, label, warnings):
    empty_rows = [
        (row_number, row.get(id_field, ""))
        for row_number, row in enumerate(rows, start=2)
        if not split_ids(row.get("evidence_ids", ""))
    ]

    if empty_rows:
        sample = ", ".join(f"第 {row_number} 行（{item_id}）" for row_number, item_id in empty_rows[:5])
        warnings.append(
            f"{label} 有 {len(empty_rows)} 行没有填写 evidence_ids。示例：{sample}"
        )


def validate_relation_refs(relations, entity_ids, warnings):
    missing_refs = []
    for row_number, row in enumerate(relations, start=2):
        relation_id = (row.get("relation_id") or "").strip()
        source = (row.get("source_entity_id") or "").strip()
        target = (row.get("target_entity_id") or "").strip()

        if source not in entity_ids:
            missing_refs.append(
                f"关系 {relation_id} 第 {row_number} 行：source_entity_id {source} 不存在于 entities.csv"
            )
        if target not in entity_ids:
            missing_refs.append(
                f"关系 {relation_id} 第 {row_number} 行：target_entity_id {target} 不存在于 entities.csv"
            )

    if missing_refs:
        warnings.append(
            "关系表存在 source/target 未匹配实体的情况，已保留原始关系。示例："
            + "；".join(missing_refs[:10])
        )


def validate_evidence_refs(rows, id_field, label, evidence_ids, warnings):
    missing_refs = []
    for row_number, row in enumerate(rows, start=2):
        item_id = (row.get(id_field) or "").strip()
        for evidence_id in split_ids(row.get("evidence_ids", "")):
            if evidence_id not in evidence_ids:
                missing_refs.append(
                    f"{label} {item_id} 第 {row_number} 行：evidence_id {evidence_id} 不存在于 evidence.csv"
                )

    if missing_refs:
        warnings.append(
            f"{label} 存在 evidence_ids 未匹配证据的情况，已保留原始引用。示例："
            + "；".join(missing_refs[:10])
        )


def validate_evidence_related_refs(evidence_rows, entity_ids, warnings):
    missing_refs = []
    for row_number, row in enumerate(evidence_rows, start=2):
        evidence_id = (row.get("evidence_id") or "").strip()
        for entity_id in split_ids(row.get("related_entity_ids", "")):
            if entity_id not in entity_ids:
                missing_refs.append(
                    f"证据 {evidence_id} 第 {row_number} 行：related_entity_id {entity_id} 不存在于 entities.csv"
                )

    if missing_refs:
        warnings.append(
            "证据表存在 related_entity_ids 未匹配实体的情况，不影响生成 graph.json。示例："
            + "；".join(missing_refs[:10])
        )


def validate_assessment_refs(assessments, entity_ids, warnings):
    missing_refs = []
    for row_number, row in enumerate(assessments, start=2):
        assessment_id = (row.get("assessment_id") or "").strip()
        target = (row.get("target_entity_id") or "").strip()

        if target not in entity_ids:
            missing_refs.append(
                f"分析判断 {assessment_id} 第 {row_number} 行：target_entity_id {target} 不存在于 entities.csv"
            )

    if missing_refs:
        warnings.append(
            "分析判断表存在 target_entity_id 未匹配实体的情况，生成 graph.json 时会过滤。示例："
            + "；".join(missing_refs[:10])
        )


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
        node_l1 = (row.get("node_l1") or "").strip()
        node_l2 = (row.get("node_l2") or "").strip()
        node_l3 = (row.get("node_l3") or "").strip()

        nodes.append(
            {
                "id": (row.get("entity_id") or "").strip(),
                "entity_id": (row.get("entity_id") or "").strip(),
                "name": (row.get("name") or "").strip(),
                "type": entity_type,
                "entity_type": entity_type,
                "industry": (row.get("industry") or "").strip(),
                "layer": layer,
                # v3 三级产业节点字段,前端主树 层→L1→L2→L3 靠这三个分组
                "node_l1": node_l1,
                "node_l2": node_l2,
                "node_l3": node_l3,
                # segment 兼容旧代码:优先旧列,没有则用 node_l2 兜底
                "segment": (row.get("segment") or node_l2 or "").strip(),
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
                "relation_id": (row.get("relation_id") or "").strip(),
                "source": (row.get("source_entity_id") or "").strip(),
                "target": (row.get("target_entity_id") or "").strip(),
                "source_entity_id": (row.get("source_entity_id") or "").strip(),
                "target_entity_id": (row.get("target_entity_id") or "").strip(),
                "type": (row.get("relation_type") or "").strip(),
                "relation_type": (row.get("relation_type") or "").strip(),
                "name": (row.get("relation_name_cn") or "").strip(),
                "relation_name_cn": (row.get("relation_name_cn") or "").strip(),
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
                "evidence_id": (row.get("evidence_id") or "").strip(),
                "title": (row.get("title") or "").strip(),
                "source_type": (row.get("source_type") or "").strip(),
                "source_org": (row.get("source_org") or "").strip(),
                "publish_date": (row.get("publish_date") or "").strip(),
                # v3 用 url,旧数据用 url_or_page;输出仍叫 url_or_page,前端字段不用改。
                "url_or_page": (row.get("url") or row.get("url_or_page") or "").strip(),
                "summary": summary,
                "description": summary,
                "related_node_ids": split_ids(row.get("related_entity_ids", "")),
                "related_entity_ids": split_ids(row.get("related_entity_ids", "")),
                "evidence_target": (row.get("evidence_target") or "").strip(),
                "credibility_score": to_int_or_original(row.get("credibility_score", "")),
            }
        )
    return evidence


def convert_assessments(rows):
    assessments = []
    for row in rows:
        assessments.append(
            {
                "id": (row.get("assessment_id") or "").strip(),
                "assessment_id": (row.get("assessment_id") or "").strip(),
                "target_entity_id": (row.get("target_entity_id") or "").strip(),
                "type": (row.get("assessment_type") or "").strip(),
                "assessment_type": (row.get("assessment_type") or "").strip(),
                "value_level": (row.get("value_level") or "").strip(),
                "score": to_int_or_original(row.get("score", "")),
                "summary": (row.get("summary") or "").strip(),
                "basis": (row.get("basis") or "").strip(),
                "evidence_ids": split_ids(row.get("evidence_ids", "")),
            }
        )
    return assessments


def dedupe_edges(edges, warnings):
    grouped = {}
    duplicate_count = 0
    for edge in edges:
        key = (edge["source"], edge["target"], edge["type"])
        existing = grouped.get(key)
        if not existing:
            grouped[key] = edge
            continue
        duplicate_count += 1
        existing_evidence = set(existing.get("evidence_ids", []))
        for evidence_id in edge.get("evidence_ids", []):
            if evidence_id not in existing_evidence:
                existing["evidence_ids"].append(evidence_id)
                existing_evidence.add(evidence_id)
        if len(edge.get("summary", "")) > len(existing.get("summary", "")):
            existing["summary"] = edge["summary"]
            existing["description"] = edge["description"]
    if duplicate_count:
        warnings.append(f"已合并 {duplicate_count} 条 source/target/type 完全相同的重复关系。")
    return list(grouped.values())


def dedupe_assessments(assessments, warnings):
    grouped = {}
    duplicate_count = 0
    for assessment in assessments:
        key = (
            assessment["target_entity_id"],
            assessment["type"],
            assessment["summary"],
        )
        existing = grouped.get(key)
        if not existing:
            grouped[key] = assessment
            continue
        duplicate_count += 1
        existing_evidence = set(existing.get("evidence_ids", []))
        for evidence_id in assessment.get("evidence_ids", []):
            if evidence_id not in existing_evidence:
                existing["evidence_ids"].append(evidence_id)
                existing_evidence.add(evidence_id)
    if duplicate_count:
        warnings.append(f"已合并 {duplicate_count} 条 target/type/summary 完全相同的重复分析判断。")
    return list(grouped.values())


def convert(args):
    warnings = []

    entity_fields, entities = read_csv(DATA_DIR / "entities.csv")
    relation_fields, relations = read_csv(DATA_DIR / "relations.csv")
    evidence_fields, evidence_rows = read_csv(DATA_DIR / "evidence.csv")

    validate_fields(entity_fields, "entities.csv")
    validate_fields(relation_fields, "relations.csv")
    validate_fields(evidence_fields, "evidence.csv")

    require_unique(entities, "entity_id", "entities.csv")
    require_unique(relations, "relation_id", "relations.csv")
    require_unique(evidence_rows, "evidence_id", "evidence.csv")

    if not evidence_rows:
        warnings.append("evidence.csv 只有表头，没有数据行。")

    entity_ids = {(row.get("entity_id") or "").strip() for row in entities}
    evidence_ids = {(row.get("evidence_id") or "").strip() for row in evidence_rows}

    validate_relation_refs(relations, entity_ids, warnings)
    validate_evidence_related_refs(evidence_rows, entity_ids, warnings)
    validate_evidence_refs(entities, "entity_id", "entities.csv", evidence_ids, warnings)
    validate_evidence_refs(relations, "relation_id", "relations.csv", evidence_ids, warnings)

    warn_empty_evidence_ids(entities, "entity_id", "entities.csv", warnings)
    warn_empty_evidence_ids(relations, "relation_id", "relations.csv", warnings)

    assessment_label, assessment_fields, assessments = read_assessments_csv()
    validate_fields(assessment_fields, "assessments.csv")
    require_unique(assessments, "assessment_id", assessment_label)
    if not assessments:
        warnings.append(f"{assessment_label} 只有表头，没有数据行。")
    validate_assessment_refs(assessments, entity_ids, warnings)
    validate_evidence_refs(assessments, "assessment_id", assessment_label, evidence_ids, warnings)
    warn_empty_evidence_ids(assessments, "assessment_id", assessment_label, warnings)

    nodes = convert_entities(entities, args.normalize_layer, args.normalize_entity_type)
    edges = convert_relations(relations)

    # 过滤悬空边:两端必须都是已存在的实体,否则前端渲染会出现断裂/报错。
    valid_node_ids = {node["id"] for node in nodes}
    kept_edges = [e for e in edges if e["source"] in valid_node_ids and e["target"] in valid_node_ids]
    dropped = len(edges) - len(kept_edges)
    if dropped:
        warnings.append(f"已过滤 {dropped} 条悬空边(端点实体不存在)。")
    kept_edges = dedupe_edges(kept_edges, warnings)

    converted_assessments = convert_assessments(assessments)
    kept_assessments = [
        item for item in converted_assessments
        if item["target_entity_id"] in valid_node_ids
    ]
    dropped_assessments = len(converted_assessments) - len(kept_assessments)
    if dropped_assessments:
        warnings.append(f"已过滤 {dropped_assessments} 条 target_entity_id 不存在的分析判断。")
    kept_assessments = dedupe_assessments(kept_assessments, warnings)

    graph = {
        "nodes": nodes,
        "edges": kept_edges,
        "evidence": convert_evidence(evidence_rows),
        "assessments": kept_assessments,
    }

    output_path = args.output.resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as file:
        json.dump(graph, file, ensure_ascii=False, indent=2)
        file.write("\n")

    print(f"输出文件：{output_path}")
    print(f"节点数：{len(graph['nodes'])}")
    print(f"关系数：{len(graph['edges'])}")
    print(f"证据数：{len(graph['evidence'])}")
    print(f"分析判断数：{len(graph['assessments'])}")
    print(f"警告数：{len(warnings)}")
    for warning in warnings:
        print(f"警告：{warning}")


def parse_args():
    parser = argparse.ArgumentParser(
        description="将 data/*.csv 转换为后端可读取的知识图谱 JSON。"
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="输出 JSON 路径。默认：backend/data/graph.json",
    )
    parser.add_argument(
        "--normalize-layer",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="规范化 layer 值，例如 基础层 -> 上游基础层。默认开启。",
    )
    parser.add_argument(
        "--normalize-entity-type",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="规范化 entity_type 值，例如 企业 -> Company。默认开启。",
    )
    return parser.parse_args()


def main():
    try:
        convert(parse_args())
    except ConversionError as error:
        print(f"错误：{error}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
