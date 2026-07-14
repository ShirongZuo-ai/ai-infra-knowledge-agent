"""问答管道 v2:LLM 意图路由 + 图算子 + v3 环节继承。全部离线,不打真实 API。"""

import unittest

from backend.services import agent_service as A
from backend.services.graph_loader import load_graph


class IntentRoutingTest(unittest.TestCase):
    """注入意图(模拟 LLM 输出)驱动 rule_agent_answer,验证分类与暴露。"""

    def setUp(self):
        self.graph = load_graph()

    def test_cooperation_question_with_intent_exposes_business_value(self):
        # v1 痛点:"值得合作"词表分不出商业价值 → 卡被暴露门丢弃。
        intent = {"intent": "商业价值", "entity_ids": ["company_inspur"], "pair_ids": []}
        result = A.rule_agent_answer(self.graph, "浪潮信息值得合作吗?", intent=intent)
        self.assertEqual(result["answer_type"], A.ANSWER_TYPES["business_value"])
        self.assertIsNotNone(result["business_value"])
        self.assertTrue(result["cooperation_value"])  # 浪潮有直评:合作价值·高

    def test_without_intent_falls_back_to_lexicon(self):
        # 回退路径 = v1 行为:定位类,不暴露商业价值卡。
        result = A.rule_agent_answer(self.graph, "浪潮信息值得合作吗?", intent=None)
        self.assertEqual(result["answer_type"], A.ANSWER_TYPES["position"])
        self.assertIsNone(result["business_value"])

    def test_invalid_intent_falls_back(self):
        result = A.rule_agent_answer(
            self.graph, "浪潮信息值得合作吗?", intent={"intent": "瞎编的", "entity_ids": []}
        )
        self.assertEqual(result["answer_type"], A.ANSWER_TYPES["position"])

    def test_intent_mapping_covers_whitelist(self):
        from backend.services.intent_service import INTENT_VALUES

        self.assertEqual(set(A.INTENT_TO_ANSWER_TYPE), INTENT_VALUES)


class OperatorContextTest(unittest.TestCase):
    def test_relation_intent_builds_paths(self):
        intent = {
            "intent": "关系",
            "entity_ids": ["company_huawei", "company_alicloud"],
            "pair_ids": ["company_huawei", "company_alicloud"],
        }
        extras = A._build_operator_context("华为和阿里云是什么关系?", intent)
        self.assertIn("relation_paths", extras)
        self.assertTrue(extras["relation_paths"]["paths"])
        self.assertIn("-[", extras["relation_paths"]["paths"][0]["chain"])

    def test_impact_intent_builds_scope(self):
        intent = {"intent": "影响", "entity_ids": ["company_nvidia"], "pair_ids": []}
        extras = A._build_operator_context("如果NVIDIA断供会波及谁?", intent)
        self.assertIn("impact_scope", extras)
        self.assertTrue(extras["impact_scope"]["downstream_levels"])

    def test_no_intent_no_extras(self):
        self.assertEqual(A._build_operator_context("随便问问", None), {})

    def test_positioning_intent_no_extras(self):
        intent = {"intent": "定位", "entity_ids": ["company_nvidia"], "pair_ids": []}
        self.assertEqual(A._build_operator_context("NVIDIA是做什么的?", intent), {})


class SegmentInheritanceV3Test(unittest.TestCase):
    """v3 修复:实体按 node_l3/l2 名称匹配 IndustryNode 环节。"""

    def test_entity_links_to_industry_node_by_l3_name(self):
        graph = load_graph()
        dell = next(n for n in graph["nodes"] if n["name"] == "戴尔")
        segments = A._segment_nodes_for_entities(graph, [dell])
        self.assertTrue(segments, "戴尔应能按 node_l3/l2 找到所属环节节点")
        self.assertTrue(all(s["type"] in {"IndustryNode", "IndustrySegment"} for s in segments))

    def test_inherited_profit_pool_for_entity_without_direct_assessment(self):
        graph = load_graph()
        # 戴尔无直评利润池,应从"训练服务器/AI服务器"环节继承。
        intent = {"intent": "利润池", "entity_ids": ["company_dell"], "pair_ids": []}
        result = A.rule_agent_answer(graph, "戴尔的利润池怎么样?", intent=intent)
        self.assertTrue(
            result["profit_pool"],
            "环节继承修复后,无直评实体应能拿到环节级利润池判断",
        )


if __name__ == "__main__":
    unittest.main()
