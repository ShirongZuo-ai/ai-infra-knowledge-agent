import argparse
import html
import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = PROJECT_ROOT / "backend" / "data" / "graph.json"
DEFAULT_OUTPUT = PROJECT_ROOT / "docs" / "graph_overview.svg"

WIDTH = 1100
HEIGHT = 720
FOCUS_NODE_ID = "segment_data_center"
MAIN_EDGE_IDS = {
    "rel_101",
    "rel_107",
    "rel_108",
    "rel_111",
    "rel_112",
    "rel_113",
    "rel_114",
    "rel_115",
}

LAYER_COLORS = {
    "上游基础层": "#2563eb",
    "中游设施层": "#059669",
    "下游服务层": "#f59e0b",
    "支撑生态层": "#7c3aed",
    "未分层": "#64748b",
}
EDGE_COLORS = {
    "SUPPLIES_TO": "#60a5fa",
    "SUPPORTS": "#34d399",
    "SERVES": "#fbbf24",
    "APPLIES_TO": "#fb923c",
    "AFFECTED_BY": "#a78bfa",
    "CONSTRAINS": "#8b5cf6",
}
FIXED_POSITIONS = {
    "segment_data_center": (570, 310),
    "segment_ai_server": (725, 330),
    "segment_ai_chip": (900, 335),
    "segment_cpu_dpu_npu": (875, 190),
    "segment_memory_storage": (830, 500),
    "segment_network_optics": (640, 130),
    "segment_cooling": (740, 170),
    "segment_power": (640, 505),
    "segment_intelligent_compute_center": (445, 240),
    "segment_compute_scheduling": (335, 165),
    "segment_integration_ops": (445, 92),
    "segment_cloud_compute": (345, 395),
    "segment_model_platform": (465, 485),
    "segment_ai_app_company": (335, 565),
    "segment_industry_customer": (220, 455),
    "segment_application_scenario": (190, 335),
    "segment_policy_regulation": (505, 415),
    "segment_security_compliance": (545, 465),
    "segment_data_resources": (505, 620),
    "segment_capital_investment": (640, 625),
    "segment_energy_low_carbon": (425, 330),
}


def escape(value: Any) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def truncate(value: str, limit: int) -> str:
    text = value.strip()
    if len(text) <= limit:
        return text
    return text[: max(1, limit - 1)] + "…"


def wrap_label(value: str, width: int = 7, max_lines: int = 2) -> List[str]:
    text = value.strip()
    if not text:
        return []
    lines = [text[index : index + width] for index in range(0, len(text), width)]
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = truncate(lines[-1], width)
    return lines


def load_graph(path: Path) -> Dict[str, List[Dict[str, Any]]]:
    with path.open("r", encoding="utf-8") as file:
        graph = json.load(file)
    return {
        "nodes": graph.get("nodes", []),
        "edges": graph.get("edges", []),
        "evidence": graph.get("evidence", []),
        "assessments": graph.get("assessments", []),
    }


def node_by_id(nodes: Iterable[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    return {node.get("id", ""): node for node in nodes if node.get("id")}


def degree_counts(edges: Iterable[Dict[str, Any]]) -> Dict[str, int]:
    degree: Dict[str, int] = defaultdict(int)
    for edge in edges:
        degree[edge.get("source", "")] += 1
        degree[edge.get("target", "")] += 1
    return degree


def grouped_assessments(assessments: Iterable[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    grouped: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for assessment in assessments:
        grouped[assessment.get("target_entity_id", "")].append(assessment)
    return grouped


def fallback_position(index: int, total: int, layer: str) -> Tuple[float, float]:
    ring = {
        "上游基础层": (815, 335, 170, -80, 105),
        "中游设施层": (500, 250, 145, -120, 80),
        "下游服务层": (315, 455, 150, -160, 125),
        "支撑生态层": (555, 520, 145, 100, 260),
    }.get(layer, (550, 360, 230, 0, 360))
    cx, cy, radius, start_deg, end_deg = ring
    if total <= 1:
        angle = math.radians((start_deg + end_deg) / 2)
    else:
        angle = math.radians(start_deg + (end_deg - start_deg) * index / (total - 1))
    return cx + radius * math.cos(angle), cy + radius * math.sin(angle)


def layout_nodes(nodes: List[Dict[str, Any]]) -> Dict[str, Tuple[float, float]]:
    positions: Dict[str, Tuple[float, float]] = {}
    grouped: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for node in nodes:
        node_id = node.get("id", "")
        if node_id in FIXED_POSITIONS:
            positions[node_id] = FIXED_POSITIONS[node_id]
        else:
            grouped[node.get("layer") or "未分层"].append(node)

    for layer, layer_nodes in grouped.items():
        layer_nodes.sort(key=lambda item: item.get("name", ""))
        for index, node in enumerate(layer_nodes):
            positions[node["id"]] = fallback_position(index, len(layer_nodes), layer)
    return positions


def unit_vector(dx: float, dy: float) -> Tuple[float, float]:
    length = math.hypot(dx, dy) or 1.0
    return dx / length, dy / length


def edge_endpoints(
    source_pos: Tuple[float, float],
    target_pos: Tuple[float, float],
    source_radius: float,
    target_radius: float,
) -> Tuple[float, float, float, float]:
    sx, sy = source_pos
    tx, ty = target_pos
    ux, uy = unit_vector(tx - sx, ty - sy)
    return sx + ux * source_radius, sy + uy * source_radius, tx - ux * target_radius, ty - uy * target_radius


def curved_path(
    start_x: float,
    start_y: float,
    end_x: float,
    end_y: float,
    curve_offset: float,
) -> Tuple[str, float, float]:
    mid_x = (start_x + end_x) / 2
    mid_y = (start_y + end_y) / 2
    dx = end_x - start_x
    dy = end_y - start_y
    ux, uy = unit_vector(-dy, dx)
    control_x = mid_x + ux * curve_offset
    control_y = mid_y + uy * curve_offset
    path = f"M {start_x:.1f} {start_y:.1f} Q {control_x:.1f} {control_y:.1f} {end_x:.1f} {end_y:.1f}"
    label_x = (start_x + 2 * control_x + end_x) / 4
    label_y = (start_y + 2 * control_y + end_y) / 4
    return path, label_x, label_y


def node_radius(node_id: str, degree: Dict[str, int]) -> int:
    if node_id == FOCUS_NODE_ID:
        return 34
    return 21 + min(7, degree.get(node_id, 0))


def render_defs() -> str:
    markers = []
    markers.append(
        '''<marker id="arrow-DEFAULT" viewBox="0 0 10 10" refX="8.8" refY="5" markerWidth="7" markerHeight="7" orient="auto">
  <path d="M 0 0 L 10 5 L 0 10 z" fill="#94a3b8"/>
</marker>'''
    )
    for edge_type, color in EDGE_COLORS.items():
        markers.append(
            f'''<marker id="arrow-{edge_type}" viewBox="0 0 10 10" refX="8.8" refY="5" markerWidth="7" markerHeight="7" orient="auto">
  <path d="M 0 0 L 10 5 L 0 10 z" fill="{color}"/>
</marker>'''
        )
    markers.append(
        '''<filter id="soft-shadow" x="-30%" y="-30%" width="160%" height="160%">
  <feDropShadow dx="0" dy="2" stdDeviation="2" flood-color="#0f172a" flood-opacity="0.18"/>
</filter>'''
    )
    return "\n".join(markers)


def render_edge(
    edge: Dict[str, Any],
    positions: Dict[str, Tuple[float, float]],
    nodes: Dict[str, Dict[str, Any]],
    degree: Dict[str, int],
    index: int,
) -> str:
    source = edge.get("source", "")
    target = edge.get("target", "")
    if source not in positions or target not in positions:
        return ""

    source_radius = node_radius(source, degree)
    target_radius = node_radius(target, degree)
    start_x, start_y, end_x, end_y = edge_endpoints(
        positions[source], positions[target], source_radius + 3, target_radius + 5
    )
    curve_offset = 22 if index % 2 == 0 else -22
    if source == FOCUS_NODE_ID or target == FOCUS_NODE_ID:
        curve_offset *= 0.55
    path, label_x, label_y = curved_path(start_x, start_y, end_x, end_y, curve_offset)
    edge_type = edge.get("type", "")
    color = EDGE_COLORS.get(edge_type, "#94a3b8")
    marker_id = edge_type if edge_type in EDGE_COLORS else "DEFAULT"
    label = truncate(edge.get("name") or edge_type, 5)
    is_main = edge.get("id") in MAIN_EDGE_IDS
    show_label = is_main or edge_type in {"CONSTRAINS", "AFFECTED_BY"}
    opacity = "0.88" if is_main else "0.45"
    stroke_width = "4.0" if is_main else "1.8"
    dash = ' stroke-dasharray="5 4"' if edge_type in {"CONSTRAINS", "AFFECTED_BY"} else ""
    source_name = nodes.get(source, {}).get("name", source)
    target_name = nodes.get(target, {}).get("name", target)
    label_svg = ""
    if show_label:
        label_fill = "#334155" if is_main else "#8b5cf6"
        label_svg = (
            f'<text x="{label_x:.1f}" y="{label_y - 4:.1f}" '
            f'class="edge-label" style="fill:{label_fill}">{escape(label)}</text>'
        )

    return f'''<g class="edge">
  <title>{escape(source_name)} → {escape(target_name)}：{escape(edge.get("summary"))}</title>
  <path d="{path}" fill="none" stroke="{color}" stroke-width="{stroke_width}" opacity="{opacity}"{dash} marker-end="url(#arrow-{marker_id})"/>
  {label_svg}
</g>'''


def render_node(
    node: Dict[str, Any],
    position: Tuple[float, float],
    degree: Dict[str, int],
    assessments_by_node: Dict[str, List[Dict[str, Any]]],
) -> str:
    node_id = node.get("id", "")
    x, y = position
    radius = node_radius(node_id, degree)
    layer = node.get("layer") or "未分层"
    color = "#f59e0b" if node_id == FOCUS_NODE_ID else LAYER_COLORS.get(layer, LAYER_COLORS["未分层"])
    text_y = y + radius + 16
    label_lines = wrap_label(node.get("name", ""), width=7, max_lines=2)
    assessment = assessments_by_node.get(node_id, [{}])[0]
    assessment_label = ""
    if assessment:
        assessment_label = f"{assessment.get('type', '')}:{assessment.get('value_level', '')}"
    label_svg = "\n".join(
        f'<text x="{x:.1f}" y="{text_y + index * 15:.1f}" class="node-label">{escape(line)}</text>'
        for index, line in enumerate(label_lines)
    )

    return f'''<g class="node">
  <title>{escape(node.get("name"))}｜{escape(node.get("summary"))}｜{escape(assessment_label)}</title>
  <circle cx="{x:.1f}" cy="{y:.1f}" r="{radius}" fill="{color}" filter="url(#soft-shadow)"/>
  <circle cx="{x - radius * 0.32:.1f}" cy="{y - radius * 0.34:.1f}" r="{radius * 0.26:.1f}" fill="#ffffff" opacity="0.18"/>
  {label_svg}
</g>'''


def render_legend(graph: Dict[str, List[Dict[str, Any]]]) -> str:
    layer_items = []
    x = 28
    y = 668
    for label, color in LAYER_COLORS.items():
        if label == "未分层":
            continue
        layer_items.append(
            f'<circle cx="{x}" cy="{y}" r="7" fill="{color}"/><text x="{x + 13}" y="{y + 5}" class="legend-text">{escape(label)}</text>'
        )
        x += 116
    stats = (
        f"节点 {len(graph['nodes'])}   关系 {len(graph['edges'])}   "
        f"证据 {len(graph['evidence'])}   分析 {len(graph['assessments'])}"
    )
    relation_items = [
        ('<line x1="690" y1="668" x2="730" y2="668" stroke="#60a5fa" stroke-width="4"/>'
         '<text x="740" y="672" class="legend-text">主链路/供应</text>'),
        ('<line x1="810" y1="668" x2="850" y2="668" stroke="#34d399" stroke-width="2" opacity="0.65"/>'
         '<text x="860" y="672" class="legend-text">支撑</text>'),
        ('<line x1="920" y1="668" x2="960" y2="668" stroke="#8b5cf6" stroke-width="2" stroke-dasharray="5 4"/>'
         '<text x="970" y="672" class="legend-text">约束/影响</text>'),
    ]
    return f'''<g class="legend">
  <text x="28" y="35" class="title">AI 基建产业链知识图谱</text>
  <text x="28" y="58" class="subtitle">按产业链层级着色，曲线箭头表示供应、支撑、服务、约束等关系</text>
  <text x="1068" y="35" class="stats">{escape(stats)}</text>
  {''.join(layer_items)}
  {''.join(relation_items)}
</g>'''


def render_svg(graph: Dict[str, List[Dict[str, Any]]]) -> str:
    nodes = node_by_id(graph["nodes"])
    positions = layout_nodes(graph["nodes"])
    degree = degree_counts(graph["edges"])
    assessments_by_node = grouped_assessments(graph["assessments"])
    edges_svg = "\n".join(
        render_edge(edge, positions, nodes, degree, index)
        for index, edge in enumerate(graph["edges"])
    )
    nodes_svg = "\n".join(
        render_node(node, positions[node["id"]], degree, assessments_by_node)
        for node in graph["nodes"]
        if node.get("id") in positions
    )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}">
<defs>
{render_defs()}
<style>
  text {{ font-family: "Noto Sans CJK SC", "Microsoft YaHei", Arial, sans-serif; }}
  .title {{ font-size: 22px; font-weight: 700; fill: #0f172a; }}
  .subtitle {{ font-size: 12px; fill: #64748b; }}
  .stats {{ font-size: 12px; fill: #64748b; text-anchor: end; }}
  .node-label {{ font-size: 13px; fill: #0f172a; text-anchor: middle; font-weight: 600; }}
  .edge-label {{ font-size: 11px; text-anchor: middle; font-weight: 700; }}
  .legend-text {{ font-size: 12px; fill: #475569; }}
</style>
</defs>
<rect width="100%" height="100%" fill="#ffffff"/>
<g class="edges">
{edges_svg}
</g>
<g class="nodes">
{nodes_svg}
</g>
{render_legend(graph)}
</svg>
'''


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Render graph.json as a force-style SVG overview.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT, help="Input graph JSON path.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Output SVG path.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    graph = load_graph(args.input)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(render_svg(graph), encoding="utf-8")
    print(f"Output: {args.output.resolve()}")
    print(f"nodes: {len(graph['nodes'])}")
    print(f"edges: {len(graph['edges'])}")
    print(f"evidence: {len(graph['evidence'])}")
    print(f"assessments: {len(graph['assessments'])}")


if __name__ == "__main__":
    main()
