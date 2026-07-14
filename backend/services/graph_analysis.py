"""基于 NetworkX 的图谱链路查询:找出任意两个主体之间的关系路径。

设计说明
- 无向多重图:产业关联不看方向也有意义(A 供给 B 与 B 依赖 A 是同一条链),且无向命中率高。
- 骨架边(HAS_SUBNODE/HAS_PRODUCT/HAS_COMPANY)与业务边一起入图,
  "华为 →生产→ 昇腾910C →属于→ 训练加速芯片"这类混合链路有产业含义;
  两点之间有多条边时,展示优先挑业务边(信息量大于结构归属)。
"""

from functools import lru_cache
from typing import Any, Dict, List, Optional

import networkx as nx

from backend.services.graph_loader import load_graph

# 骨架边:产业结构归属。
SKELETON_EDGES = {"HAS_SUBNODE", "PART_OF_NODE", "HAS_PRODUCT", "HAS_COMPANY"}


class GraphAnalyzer:
    def __init__(self, graph_data: Dict[str, Any]):
        self.nodes: Dict[str, Dict[str, Any]] = {n["id"]: n for n in graph_data["nodes"] if n.get("id")}
        self.edges: List[Dict[str, Any]] = [
            e
            for e in graph_data["edges"]
            if e.get("source") in self.nodes and e.get("target") in self.nodes
        ]

        # 无向多重图:保留每条边的类型/中文名,取路径时挑一条代表边。
        self.undirected = nx.MultiGraph()
        for node_id in self.nodes:
            self.undirected.add_node(node_id)
        for edge in self.edges:
            self.undirected.add_edge(
                edge["source"],
                edge["target"],
                type=edge.get("type", ""),
                name=edge.get("name", ""),
                summary=edge.get("summary", ""),
                edge_id=edge.get("id", ""),
            )

    # ---------- 名称/ID 解析 ----------
    def resolve(self, keyword: str) -> Optional[str]:
        """按 ID 精确匹配 → 名称精确匹配 → 名称包含匹配(取名字最短者,最具体)。"""
        keyword = (keyword or "").strip()
        if not keyword:
            return None
        if keyword in self.nodes:
            return keyword
        lowered = keyword.lower()
        exact = [nid for nid, n in self.nodes.items() if n.get("name", "").lower() == lowered]
        if exact:
            return exact[0]
        fuzzy = [nid for nid, n in self.nodes.items() if lowered in n.get("name", "").lower()]
        if fuzzy:
            return min(fuzzy, key=lambda nid: len(self.nodes[nid].get("name", "")))
        return None

    def _brief(self, node_id: str) -> Dict[str, Any]:
        node = self.nodes[node_id]
        return {
            "id": node_id,
            "name": node.get("name", ""),
            "type": node.get("type", ""),
            "layer": node.get("layer", ""),
            "summary": node.get("summary", ""),
        }

    def _pick_edge(self, source: str, target: str) -> Dict[str, Any]:
        """两点间可能有多条边,优先挑业务边(比骨架边信息量大)。"""
        candidates = list(self.undirected.get_edge_data(source, target, default={}).values())
        if not candidates:
            return {"type": "", "name": "", "summary": ""}
        business = [c for c in candidates if c.get("type") not in SKELETON_EDGES]
        return (business or candidates)[0]

    def _path_payload(self, path: List[str]) -> Dict[str, Any]:
        steps = []
        for source, target in zip(path, path[1:]):
            edge = self._pick_edge(source, target)
            steps.append(
                {
                    "source": self._brief(source),
                    "target": self._brief(target),
                    "relation_type": edge.get("type", ""),
                    "relation_name": edge.get("name", ""),
                    "summary": edge.get("summary", ""),
                }
            )
        return {"nodes": [self._brief(nid) for nid in path], "steps": steps, "length": len(path) - 1}

    # ---------- 链路查询 ----------
    def find_paths(self, source_kw: str, target_kw: str, k: int = 3, cutoff: int = 6) -> Dict[str, Any]:
        source = self.resolve(source_kw)
        target = self.resolve(target_kw)
        if not source or not target:
            missing = source_kw if not source else target_kw
            return {"ok": False, "error": f"找不到主体:{missing}"}
        if source == target:
            return {"ok": False, "error": "起点和终点是同一个主体"}
        if not nx.has_path(self.undirected, source, target):
            return {
                "ok": True,
                "source": self._brief(source),
                "target": self._brief(target),
                "paths": [],
                "message": "两个主体在图谱中不连通",
            }
        # 最短路径打头,再补最多 k-1 条不超过 cutoff 的简单路径(去重)。
        shortest = nx.shortest_path(self.undirected, source, target)
        paths = [shortest]
        try:
            for path in nx.shortest_simple_paths(nx.Graph(self.undirected), source, target):
                if path == shortest:
                    continue
                if len(path) - 1 > max(cutoff, len(shortest) - 1 + 2):
                    break
                paths.append(path)
                if len(paths) >= k:
                    break
        except nx.NetworkXError:
            pass
        return {
            "ok": True,
            "source": self._brief(source),
            "target": self._brief(target),
            "paths": [self._path_payload(p) for p in paths],
        }


@lru_cache(maxsize=1)
def get_analyzer() -> GraphAnalyzer:
    return GraphAnalyzer(load_graph())
