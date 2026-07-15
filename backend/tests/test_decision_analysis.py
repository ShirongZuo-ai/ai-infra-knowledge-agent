import unittest
from typing import Any, Dict, List, Optional
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app import app
from backend.services.decision_service import DecisionRequestData, analyze_market_entry
from backend.services.graph_loader import load_graph
from backend.services.web_search import WebSearchError, WebSearchProvider, WebSearchProviderChain


class RecordingProvider(WebSearchProvider):
    def __init__(self, results: Optional[List[Dict[str, Any]]] = None, fail: bool = False) -> None:
        self.calls: List[str] = []
        self.results = results or []
        self.fail = fail

    def search(self, query: str, max_results: int = 5) -> List[Dict[str, Any]]:
        self.calls.append(query)
        if self.fail:
            raise WebSearchError("mock failure")
        return self.results[:max_results]


class DecisionAnalysisTest(unittest.TestCase):
    def setUp(self) -> None:
        self.graph = load_graph()
        self.llm_config_patch = patch("backend.services.decision_service.is_llm_configured", return_value=False)
        self.llm_config_patch.start()

    def tearDown(self) -> None:
        self.llm_config_patch.stop()

    def test_graph_only_success_does_not_call_web_provider(self) -> None:
        provider = RecordingProvider()
        result = analyze_market_entry(
            self.graph,
            DecisionRequestData(
                question="一家具有软件开发和系统集成能力、预算中等的企业，准备进入 AI 基建产业链，应该优先进入哪个环节？",
                retrieval_mode="graph_only",
                constraints={"company_capabilities": ["软件开发", "系统集成"], "budget_level": "medium"},
            ),
            web_provider=provider,
        )

        self.assertEqual(result["retrieval_mode_used"], "graph_only")
        self.assertGreater(len(result["candidate_segments"]), 0)
        self.assertEqual(provider.calls, [])
        self.assertEqual(result["web_sources"], [])

    def test_graph_web_returns_external_sources(self) -> None:
        provider = RecordingProvider(
            [
                {
                    "title": "AI infra market report",
                    "url": "https://example.com/report",
                    "domain": "example.com",
                    "snippet": "market entry signal",
                    "published_at": None,
                    "accessed_at": "2026-07-14T00:00:00+00:00",
                    "query": "q",
                }
            ]
        )

        result = analyze_market_entry(
            self.graph,
            DecisionRequestData(question="AI 基建新进入者应该进入哪个环节？", retrieval_mode="graph_web"),
            web_provider=provider,
        )

        self.assertEqual(result["retrieval_mode_requested"], "graph_web")
        self.assertEqual(result["retrieval_mode_used"], "graph_web")
        self.assertEqual(result["web_sources"][0]["url"], "https://example.com/report")
        self.assertGreater(len(provider.calls), 0)

    def test_graph_web_failure_degrades_to_graph_only(self) -> None:
        result = analyze_market_entry(
            self.graph,
            DecisionRequestData(question="AI 基建新进入者应该进入哪个环节？", retrieval_mode="graph_web"),
            web_provider=RecordingProvider(fail=True),
        )

        self.assertEqual(result["retrieval_mode_requested"], "graph_web")
        self.assertEqual(result["retrieval_mode_used"], "graph_only")
        self.assertEqual(result["web_sources"], [])
        self.assertTrue(any("降级" in item for item in result["limitations"]))
        self.assertTrue(any("mock failure" in item for item in result["limitations"]))

    def test_graph_web_fallback_provider_runs_after_first_failure(self) -> None:
        first = RecordingProvider(fail=True)
        second = RecordingProvider(
            [
                {
                    "title": "AI server market",
                    "url": "https://example.com/ai-server",
                    "domain": "example.com",
                    "snippet": "AI server market signal",
                    "published_at": None,
                    "accessed_at": "2026-07-14T00:00:00+00:00",
                    "query": "q",
                    "provider": "mock",
                }
            ]
        )

        result = analyze_market_entry(
            self.graph,
            DecisionRequestData(question="AI 基建新进入者应该进入哪个环节？", retrieval_mode="graph_web"),
            web_provider=WebSearchProviderChain([first, second]),
        )

        self.assertEqual(result["retrieval_mode_used"], "graph_web")
        self.assertGreater(len(first.calls), 0)
        self.assertGreater(len(second.calls), 0)
        self.assertEqual(result["web_sources"][0]["url"], "https://example.com/ai-server")

    def test_graph_web_empty_sources_does_not_fabricate_url(self) -> None:
        result = analyze_market_entry(
            self.graph,
            DecisionRequestData(question="AI 基建新进入者应该进入哪个环节？", retrieval_mode="graph_web"),
            web_provider=RecordingProvider(results=[]),
        )

        self.assertEqual(result["retrieval_mode_used"], "graph_only")
        self.assertEqual(result["web_sources"], [])
        self.assertTrue(any("未伪造 URL" in item or "全部失败" in item for item in result["limitations"]))

    def test_minimal_request_and_empty_constraints_work(self) -> None:
        result = analyze_market_entry(
            self.graph,
            DecisionRequestData(question="应该优先进入哪个 AI 基建环节？", constraints={}),
        )

        self.assertEqual(result["scenario"], "market_entry")
        self.assertEqual(result["retrieval_mode_used"], "graph_only")
        self.assertIn("answer", result)

    def test_invalid_retrieval_mode_raises_value_error(self) -> None:
        with self.assertRaises(ValueError):
            analyze_market_entry(
                self.graph,
                DecisionRequestData(question="q", retrieval_mode="bad"),
            )

    def test_insufficient_graph_returns_low_confidence_and_limitations(self) -> None:
        result = analyze_market_entry(
            {"nodes": [], "edges": [], "evidence": [], "assessments": []},
            DecisionRequestData(question="应该进入哪个环节？"),
        )

        self.assertEqual(result["confidence"]["level"], "low")
        self.assertGreater(len(result["limitations"]), 0)
        self.assertEqual(result["candidate_segments"], [])

    def test_trace_ids_exist_in_graph(self) -> None:
        result = analyze_market_entry(
            self.graph,
            DecisionRequestData(question="AI 基建新进入者应该进入哪个环节？"),
        )
        node_ids = {item["id"] for item in self.graph["nodes"]}
        edge_ids = {item["id"] for item in self.graph["edges"]}
        evidence_ids = {item["id"] for item in self.graph["evidence"]}
        assessment_ids = {item["id"] for item in self.graph["assessments"]}

        self.assertTrue(set(result["trace"]["matched_entity_ids"]).issubset(node_ids))
        self.assertTrue(set(result["trace"]["matched_relation_ids"]).issubset(edge_ids))
        self.assertTrue(set(result["trace"]["matched_evidence_ids"]).issubset(evidence_ids))
        self.assertTrue(set(result["trace"]["matched_assessment_ids"]).issubset(assessment_ids))

    def test_llm_json_error_uses_fallback(self) -> None:
        with patch("backend.services.decision_service.is_llm_configured", return_value=True), patch(
            "backend.services.decision_service.generate_structured_answer",
            side_effect=ValueError("bad json"),
        ):
            result = analyze_market_entry(
                self.graph,
                DecisionRequestData(question="AI 基建新进入者应该进入哪个环节？"),
            )

        self.assertIn("建议优先关注", result["answer"])

    def test_backend_answer_uses_chinese_dimension_labels(self) -> None:
        result = analyze_market_entry(
            self.graph,
            DecisionRequestData(question="AI 基建新进入者应该进入哪个环节？"),
        )

        combined = result["answer"] + result["recommendation"].get("summary", "") + " ".join(result["limitations"])
        self.assertIn("企业能力匹配度", combined)
        self.assertNotIn("capability_fit=", combined)
        self.assertNotIn("unknown 维度", combined)

    def test_api_minimal_request_works_and_legacy_ask_still_runs(self) -> None:
        client = TestClient(app)
        decision = client.post("/api/decision-analysis", json={"question": "应该进入哪个 AI 基建环节？"})
        self.assertEqual(decision.status_code, 200)
        self.assertIn("candidate_segments", decision.json())

        ask = client.post("/api/ask", json={"question": "AI服务器属于哪个环节？"})
        self.assertEqual(ask.status_code, 200)
        self.assertIn("answer", ask.json())


if __name__ == "__main__":
    unittest.main()
