"""基于 NetworkX 的图谱分析引擎:链路查询、上下游追溯、枢纽度量。

设计说明
- 图按无向 + 有向两套构建:链路查询用无向(产业关联不看方向也有意义,且命中率高),
  上下游追溯用有向(供给/服务/生产是有方向的业务流)。
- 骨架边(HAS_SUBNODE/HAS_PRODUCT/HAS_COMPANY)与业务边一起入图,
  路径里"华为 →生产→ 昇腾910C →属于→ 训练加速芯片"这类混合链路是有产业含义的。
- 枢纽度量只在"实体图"(剔除 IndustryNode 骨架)上算,避免结构节点天然高分淹没真实玩家。
"""

from functools import lru_cache
from typing import Any, Dict, List, Optional

import networkx as nx

from backend.services.graph_loader import load_graph

# 有明确业务方向的边:上游 --(供给/生产/支撑)--> 下游。
DIRECTED_BUSINESS_EDGES = {
    "SUPPLIES_TO",
    "SELLS_TO",
    "SERVES",
    "PRODUCES",
    "PROVIDES_PRODUCT",
    "SUPPORTS",
    "SUPPORTS_NODE",
    "SUPPORTS_PRODUCT",
    "DISTRIBUTES_FOR",
}

# 骨架边:产业结构归属,不参与上下游业务流追溯。
SKELETON_EDGES = {"HAS_SUBNODE", "PART_OF_NODE", "HAS_PRODUCT", "HAS_COMPANY"}

ENTITY_TYPES = {"Company", "ProductService", "Technology", "ApplicationScenario"}


class GraphAnalyzer:
    def __init__(self, graph_data: Dict[str, Any]):
        self.nodes: Dict[str, Dict[str, Any]] = {n["id"]: n for n in graph_data["nodes"] if n.get("id")}
        self.edges: List[Dict[str, Any]] = [
            e
            for e in graph_data["edges"]
            if e.get("source") in self.nodes and e.get("target") in self.nodes
        ]

        # 无向多重图:链路查询(保留每条边的类型/中文名,取路径时挑一条代表边)。
        self.undirected = nx.MultiGraph()
        # 有向图:业务流追溯。
        self.directed = nx.MultiDiGraph()
        for node_id in self.nodes:
            self.undirected.add_node(node_id)
            self.directed.add_node(node_id)
        for edge in self.edges:
            attrs = {
                "type": edge.get("type", ""),
                "name": edge.get("name", ""),
                "summary": edge.get("summary", ""),
                "edge_id": edge.get("id", ""),
                # 无向图会丢方向,保留原始起点用于还原真实边方向(A支撑B ≠ B支撑A)。
                "src": edge.get("source", ""),
            }
            self.undirected.add_edge(edge["source"], edge["target"], **attrs)
            if edge.get("type") in DIRECTED_BUSINESS_EDGES:
                self.directed.add_edge(edge["source"], edge["target"], **attrs)

        # 实体子图(无向,剔除骨架节点):枢纽度量用。
        entity_ids = {nid for nid, n in self.nodes.items() if n.get("type") in ENTITY_TYPES}
        self.entity_graph = nx.Graph()
        self.entity_graph.add_nodes_from(entity_ids)
        for edge in self.edges:
            if edge["source"] in entity_ids and edge["target"] in entity_ids:
                self.entity_graph.add_edge(edge["source"], edge["target"])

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

    def _pick_edge(self, graph: nx.MultiGraph, source: str, target: str) -> Dict[str, Any]:
        """两点间可能有多条边,优先挑业务边(比骨架边信息量大)。"""
        candidates = list(graph.get_edge_data(source, target, default={}).values())
        if not candidates:
            return {"type": "", "name": "", "summary": ""}
        business = [c for c in candidates if c.get("type") not in SKELETON_EDGES]
        return (business or candidates)[0]

    def _path_payload(self, path: List[str]) -> Dict[str, Any]:
        steps = []
        for source, target in zip(path, path[1:]):
            edge = self._pick_edge(self.undirected, source, target)
            steps.append(
                {
                    "source": self._brief(source),
                    "target": self._brief(target),
                    "relation_type": edge.get("type", ""),
                    "relation_name": edge.get("name", ""),
                    "summary": edge.get("summary", ""),
                    # forward=边的真实方向与行进方向一致;reverse=真实方向相反(如"华为云支撑华为")。
                    "direction": "forward" if edge.get("src", source) == source else "reverse",
                }
            )
        return {"nodes": [self._brief(nid) for nid in path], "steps": steps, "length": len(path) - 1}

    # ---------- 能力 1:链路查询 ----------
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

    # ---------- 能力 2:上下游追溯 ----------
    def trace(self, keyword: str, direction: str = "downstream", depth: int = 3) -> Dict[str, Any]:
        node_id = self.resolve(keyword)
        if not node_id:
            return {"ok": False, "error": f"找不到主体:{keyword}"}
        graph = self.directed if direction == "downstream" else self.directed.reverse(copy=False)
        depth = max(1, min(depth, 5))
        levels: List[List[Dict[str, Any]]] = []
        seen = {node_id}
        frontier = [node_id]
        for _ in range(depth):
            next_frontier: List[str] = []
            level: List[Dict[str, Any]] = []
            for current in frontier:
                for _, neighbor, data in graph.out_edges(current, data=True):
                    if neighbor in seen:
                        continue
                    seen.add(neighbor)
                    next_frontier.append(neighbor)
                    level.append(
                        {
                            **self._brief(neighbor),
                            "via": self._brief(current)["name"],
                            "via_id": current,
                            "relation_type": data.get("type", ""),
                            "relation_name": data.get("name", ""),
                        }
                    )
            if not level:
                break
            levels.append(level)
            frontier = next_frontier
        return {
            "ok": True,
            "node": self._brief(node_id),
            "direction": direction,
            "levels": levels,
            "total": sum(len(level) for level in levels),
        }

    # ---------- 能力 3:枢纽度量 ----------
    @staticmethod
    def _pagerank(graph: nx.Graph, damping: float = 0.85, iterations: int = 50) -> Dict[str, float]:
        """幂迭代 PageRank(纯 Python 实现,避免给项目引入 scipy/numpy 重依赖)。"""
        n = graph.number_of_nodes()
        if n == 0:
            return {}
        rank = {node: 1.0 / n for node in graph.nodes()}
        for _ in range(iterations):
            next_rank = {node: (1.0 - damping) / n for node in graph.nodes()}
            for node in graph.nodes():
                degree = graph.degree(node)
                if degree == 0:
                    continue
                share = damping * rank[node] / degree
                for neighbor in graph.neighbors(node):
                    next_rank[neighbor] += share
            rank = next_rank
        return rank

    def centrality(self, method: str = "pagerank", limit: int = 10) -> Dict[str, Any]:
        graph = self.entity_graph
        if graph.number_of_nodes() == 0:
            return {"ok": True, "method": method, "items": []}
        if method == "degree":
            scores = dict(graph.degree())
        elif method == "betweenness":
            scores = nx.betweenness_centrality(graph)
        else:
            method = "pagerank"
            scores = self._pagerank(graph)
        limit = max(1, min(limit, 50))
        ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)[:limit]
        items = []
        for node_id, score in ranked:
            items.append(
                {
                    **self._brief(node_id),
                    "score": round(float(score), 6),
                    "degree": graph.degree(node_id),
                }
            )
        return {"ok": True, "method": method, "items": items}


@lru_cache(maxsize=1)
def get_analyzer() -> GraphAnalyzer:
    return GraphAnalyzer(load_graph())
