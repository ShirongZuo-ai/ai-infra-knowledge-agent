import unittest
from typing import List, Optional

from backend.services.agent_service import (
    ANSWER_TYPES,
    _business_value_grade,
    calculate_business_value,
    rule_agent_answer,
)
from backend.services.graph_loader import load_graph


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
        self.assertEqual(result["business_value"]["inherited_from"], ["GPU"])


if __name__ == "__main__":
    unittest.main()
