import unittest

from backend.services.graph_analysis import GraphAnalyzer


def _graph() -> dict:
    """迷你产业链:环节A -> 产品P(企业C1生产) ; C1 供给 C2 ; C2 竞争 C3。"""
    nodes = [
        {"id": "node_a", "name": "环节A", "type": "IndustryNode", "layer": "上游基础层", "summary": ""},
        {"id": "prod_p", "name": "产品P", "type": "ProductService", "layer": "上游基础层", "summary": ""},
        {"id": "co_1", "name": "企业一", "type": "Company", "layer": "上游基础层", "summary": ""},
        {"id": "co_2", "name": "企业二", "type": "Company", "layer": "中游设施层", "summary": ""},
        {"id": "co_3", "name": "企业三", "type": "Company", "layer": "中游设施层", "summary": ""},
        {"id": "co_isolated", "name": "孤岛企业", "type": "Company", "layer": "下游服务层", "summary": ""},
    ]
    edges = [
        {"id": "e1", "source": "node_a", "target": "prod_p", "type": "HAS_PRODUCT", "name": "对应产品"},
        {"id": "e2", "source": "co_1", "target": "prod_p", "type": "PRODUCES", "name": "生产"},
        {"id": "e3", "source": "co_1", "target": "co_2", "type": "SUPPLIES_TO", "name": "供给"},
        {"id": "e4", "source": "co_2", "target": "co_3", "type": "COMPETES_WITH", "name": "竞争"},
    ]
    return {"nodes": nodes, "edges": edges, "evidence": [], "assessments": []}


class GraphAnalyzerTest(unittest.TestCase):
    def setUp(self):
        self.analyzer = GraphAnalyzer(_graph())

    def test_resolve_by_id_name_and_fuzzy(self):
        self.assertEqual(self.analyzer.resolve("co_1"), "co_1")
        self.assertEqual(self.analyzer.resolve("企业一"), "co_1")
        self.assertEqual(self.analyzer.resolve("产品"), "prod_p")  # 包含匹配
        self.assertIsNone(self.analyzer.resolve("不存在的主体"))

    def test_find_paths_shortest_first(self):
        result = self.analyzer.find_paths("企业一", "企业三")
        self.assertTrue(result["ok"])
        self.assertGreaterEqual(len(result["paths"]), 1)
        shortest = result["paths"][0]
        self.assertEqual(shortest["length"], 2)  # 企业一 -供给-> 企业二 -竞争-> 企业三
        names = [node["name"] for node in shortest["nodes"]]
        self.assertEqual(names, ["企业一", "企业二", "企业三"])
        # 第一步应挑业务边(供给),不是骨架边
        self.assertEqual(shortest["steps"][0]["relation_type"], "SUPPLIES_TO")

    def test_find_paths_disconnected(self):
        result = self.analyzer.find_paths("企业一", "孤岛企业")
        self.assertTrue(result["ok"])
        self.assertEqual(result["paths"], [])

    def test_find_paths_missing_entity(self):
        result = self.analyzer.find_paths("企业一", "没有这家")
        self.assertFalse(result["ok"])

    def test_find_paths_same_entity_rejected(self):
        result = self.analyzer.find_paths("企业一", "co_1")
        self.assertFalse(result["ok"])


if __name__ == "__main__":
    unittest.main()
