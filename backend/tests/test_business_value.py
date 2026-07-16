import unittest
from typing import List, Optional

from backend.services.agent_service import (
    ANSWER_TYPES,
    _business_value_grade,
    calculate_business_value,
    rule_agent_answer,
)
from backend.services.graph_loader import load_graph
from backend.services.qa_service import answer_question


def _assessment(
    item_id: str,
    assessment_type: str,
    score: int,
    evidence_ids: Optional[List[str]] = None,
) -> dict:
    return {
        "id": item_id,
        "target_entity_id": "node_a",
        "type": assessment_type,
        "value_level": "",
        "score": score,
        "summary": assessment_type,
        "basis": "test basis",
        "evidence_ids": evidence_ids or [f"ev_{item_id}"],
        "scope": "entity",
    }


def _business_value(payload: dict) -> Optional[dict]:
    return calculate_business_value(payload, ANSWER_TYPES["business_value"], "general")


class BusinessValueTest(unittest.TestCase):
    def test_three_supported_positive_dimensions_are_renormalized_near_80(self) -> None:
        result = _business_value(
            {
                "value_role": [_assessment("a", "价值作用", 80)],
                "profit_pool": [_assessment("b", "利润池", 80)],
                "control_points": [_assessment("c", "控制点强度", 80)],
            }
        )

        self.assertIsNotNone(result)
        self.assertEqual(result["score"], 80)

    def test_risk_is_deducted_after_positive_score(self) -> None:
        all_positive = {
            "value_role": [_assessment("a", "价值作用", 100)],
            "profit_pool": [_assessment("b", "利润池", 100)],
            "control_points": [_assessment("c", "控制点强度", 100)],
            "market_opportunity": [_assessment("d", "市场空间", 100)],
        }

        no_risk = _business_value({**all_positive, "risks": [_assessment("r0", "风险水平", 0)]})
        high_risk = _business_value({**all_positive, "risks": [_assessment("r1", "风险水平", 100)]})

        self.assertIsNotNone(no_risk)
        self.assertIsNotNone(high_risk)
        self.assertEqual(no_risk["score"], 100)
        self.assertEqual(high_risk["score"], 85)

    def test_no_assessment_returns_none(self) -> None:
        self.assertIsNone(_business_value({}))

    def test_evidence_count_is_deduplicated(self) -> None:
        result = _business_value(
            {
                "value_role": [_assessment("a", "价值作用", 80, ["ev_same"])],
                "profit_pool": [_assessment("b", "利润池", 80, ["ev_same"])],
                "control_points": [_assessment("c", "控制点强度", 80, ["ev_other"])],
            }
        )

        self.assertIsNotNone(result)
        self.assertEqual(result["evidence_count"], 2)

    def test_grade_boundaries(self) -> None:
        cases = [
            (39, "E"),
            (40, "D"),
            (54, "D"),
            (55, "C"),
            (69, "C"),
            (70, "B"),
            (84, "B"),
            (85, "A"),
        ]
        for score, grade in cases:
            with self.subTest(score=score):
                self.assertEqual(_business_value_grade(score), grade)

    def test_entry_question_does_not_change_base_business_value_score(self) -> None:
        graph = load_graph()
        base = rule_agent_answer(graph, "AI服务器商业价值如何？")
        entry = rule_agent_answer(graph, "AI服务器值得进入吗？")

        self.assertEqual(base["business_value"]["score"], entry["business_value"]["score"])
        self.assertEqual(base["business_value"]["grade"], entry["business_value"]["grade"])

    def test_context_prefix_does_not_override_explicit_entity(self) -> None:
        graph = load_graph()
        result = rule_agent_answer(graph, "关于AI芯片：H100商业价值如何？")

        self.assertEqual(result["entities"][0]["name"], "NVIDIA H100 GPU")
        self.assertIn("训练GPU", result["business_value"]["inherited_from"])

    def test_dell_position_question_does_not_return_broad_profit_pool(self) -> None:
        graph = load_graph()
        result = rule_agent_answer(graph, "关于戴尔：这家企业为什么重要？在 AI 基建产业链里处于什么位置？")

        self.assertEqual(result["entities"][0]["name"], "戴尔")
        self.assertEqual(result["answer_type"], ANSWER_TYPES["comprehensive"])
        self.assertEqual(result["profit_pool"], [])
        self.assertIsNone(result["business_value"])
        self.assertNotIn("Blackwell", result["answer"])
        self.assertNotIn("Rubin", result["answer"])

    def test_dell_profit_pool_inherits_only_direct_segment(self) -> None:
        graph = load_graph()
        result = rule_agent_answer(graph, "戴尔的利润池如何？")
        profit_pool = result["profit_pool"]

        self.assertEqual(result["entities"][0]["name"], "戴尔")
        self.assertEqual(
            [item["target_entity_id"] for item in profit_pool],
            ["node_l3_training_server"],
        )
        self.assertTrue(all(item["scope"] == "segment" for item in profit_pool))
        self.assertEqual(profit_pool[0]["inherited_from_name"], "训练服务器")
        self.assertEqual(profit_pool[0]["relation_to_subject"], "segment_profit_pool")
        self.assertTrue(all(item["status"] in {"初步判断", "候选利润池", "待验证"} for item in profit_pool))
        self.assertFalse(any("gpu" in item["target_entity_id"] and "server" not in item["target_entity_id"] for item in profit_pool))
        self.assertFalse(any("NVIDIA" in evidence_id for item in profit_pool for evidence_id in item["evidence_ids"]))

    def test_gpu_profit_pool_mentions_head_concentration_without_parent_duplication(self) -> None:
        graph = load_graph()
        result = rule_agent_answer(graph, "GPU是不是高利润池？")
        profit_pool = result["profit_pool"]

        self.assertEqual([item["target_entity_id"] for item in profit_pool], ["node_l3_training_gpu", "node_l3_inference_gpu"])
        self.assertTrue(all(item["scope"] == "segment" for item in profit_pool))
        self.assertNotIn("node_l2_ai_accelerator", {item["target_entity_id"] for item in profit_pool})

    def test_h100_business_value_uses_single_inherited_gpu_profit_pool(self) -> None:
        graph = load_graph()
        result = rule_agent_answer(graph, "H100商业价值如何？")
        business_value = result["business_value"]

        self.assertEqual(result["entities"][0]["name"], "NVIDIA H100 GPU")
        self.assertEqual(result["profit_pool"][0]["target_entity_id"], "node_l3_training_gpu")
        self.assertEqual(result["profit_pool"][0]["scope"], "segment")
        self.assertEqual(result["profit_pool"][0]["inherited_from_name"], "训练GPU")
        self.assertIn("训练GPU", business_value["inherited_from"])
        self.assertGreaterEqual(len(result["profit_pool"]), 1)

    def test_ai_chip_profit_pool_with_weak_evidence_is_downgraded(self) -> None:
        graph = load_graph()
        result = rule_agent_answer(graph, "AI芯片是不是高利润池？")

        self.assertEqual(result["profit_pool"], [])
        self.assertIn("未匹配到利润池 assessment", result["limitations"])

    def test_parent_child_profit_pool_dedupes_to_question_granularity(self) -> None:
        graph = load_graph()
        result = rule_agent_answer(graph, "AI芯片和GPU是不是高利润池？")
        targets = [item["target_entity_id"] for item in result["profit_pool"]]

        self.assertEqual(targets, ["node_l3_training_gpu", "node_l3_inference_gpu"])

    def test_repeated_profit_evidence_is_counted_once(self) -> None:
        result = _business_value(
            {
                "value_role": [_assessment("a", "价值作用", 80, ["ev_same"])],
                "profit_pool": [_assessment("b", "利润池", 80, ["ev_same", "ev_same"])],
                "control_points": [_assessment("c", "控制点强度", 80, ["ev_same"])],
            }
        )

        self.assertIsNotNone(result)
        self.assertEqual(result["evidence_count"], 1)

    def test_legacy_ask_dell_profit_pool_is_scoped(self) -> None:
        graph = load_graph()
        result = answer_question(graph, "戴尔的利润池如何？")

        self.assertEqual(result["matched_nodes"][0]["name"], "戴尔")
        self.assertEqual(
            [item["target_entity_id"] for item in result["profit_pool"]],
            ["node_l3_training_server", "node_l3_inference_server", "node_l3_gpu_server_system"],
        )
        self.assertFalse(any("gpu" in item["target_entity_id"] and "server" not in item["target_entity_id"] for item in result["profit_pool"]))

    def test_industry_business_value_uses_industry_scope(self) -> None:
        graph = load_graph()
        result = rule_agent_answer(
            graph,
            "AI 基建产业链的商业价值如何？",
            intent={"intent": "商业价值", "entity_ids": ["node_l2_liquid_system"], "pair_ids": []},
        )
        business_value = result["business_value"]

        self.assertEqual(business_value["scope"], "industry")
        self.assertEqual(business_value["target_name"], "AI 基建产业链")
        self.assertGreaterEqual(business_value["assessment_count"], 1)
        self.assertNotIn("综合来看，液冷系统", result["answer"])
        self.assertIn("AI 基建产业链", result["answer"])

    def test_entity_business_value_uses_explicit_entity_scope(self) -> None:
        graph = load_graph()
        result = rule_agent_answer(graph, "液冷系统的商业价值如何？")
        business_value = result["business_value"]

        self.assertEqual(result["entities"][0]["name"], "液冷系统")
        self.assertEqual(business_value["scope"], "entity")
        self.assertEqual(business_value["target_name"], "液冷系统")

    def test_segment_business_value_uses_explicit_segment_scope(self) -> None:
        graph = load_graph()
        result = rule_agent_answer(graph, "AI 服务器环节的商业价值如何？")
        business_value = result["business_value"]

        self.assertEqual(result["entities"][0]["name"], "AI服务器")
        self.assertEqual(business_value["scope"], "segment")
        self.assertEqual(business_value["target_name"], "AI服务器")
        self.assertIn("产业环节评估", result["answer"])

    def test_context_pronoun_business_value_uses_context_entity(self) -> None:
        graph = load_graph()
        result = rule_agent_answer(graph, "关于液冷系统：它的商业价值如何？")
        business_value = result["business_value"]

        self.assertEqual(result["entities"][0]["name"], "液冷系统")
        self.assertEqual(business_value["scope"], "entity")
        self.assertEqual(business_value["target_name"], "液冷系统")

    def test_ambiguous_business_value_does_not_use_search_first_node(self) -> None:
        graph = load_graph()
        result = rule_agent_answer(graph, "商业价值如何？")
        business_value = result["business_value"]

        self.assertEqual(result["entities"], [])
        self.assertEqual(business_value["scope"], "unknown")
        self.assertEqual(business_value["target_name"], "未指定对象")
        self.assertIsNone(business_value["score"])
        self.assertIn("没有明确商业价值分析对象", result["answer"])

    def test_bad_llm_link_is_ignored_when_not_explicit_in_question(self) -> None:
        graph = load_graph()
        result = rule_agent_answer(
            graph,
            "AI 基建产业链的商业价值如何？",
            intent={"intent": "商业价值", "entity_ids": ["tech_zero_trust_security"], "pair_ids": []},
        )

        self.assertEqual(result["business_value"]["scope"], "industry")
        self.assertEqual(result["business_value"]["target_name"], "AI 基建产业链")
        self.assertNotEqual(result["entities"][0]["id"], "tech_zero_trust_security")


if __name__ == "__main__":
    unittest.main()
