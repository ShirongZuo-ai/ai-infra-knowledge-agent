import unittest
import time
from typing import Any, Dict, List, Optional
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app import app
from backend.services.decision_service import DecisionRequestData, analyze_market_entry
from backend.services.graph_loader import load_graph
from backend.services.web_search import (
    WebSearchError,
    WebSearchProvider,
    WebSearchProviderChain,
    get_default_web_search_provider,
)


class RecordingProvider(WebSearchProvider):
    def __init__(
        self,
        results: Optional[List[Dict[str, Any]]] = None,
        fail: bool = False,
        name: str = "recording",
        delay_seconds: float = 0,
        exception: Optional[Exception] = None,
    ) -> None:
        self.name = name
        self.calls: List[str] = []
        self.results = results or []
        self.fail = fail
        self.delay_seconds = delay_seconds
        self.exception = exception

    def search(self, query: str, max_results: int = 5) -> List[Dict[str, Any]]:
        self.calls.append(query)
        if self.delay_seconds:
            time.sleep(self.delay_seconds)
        if self.exception:
            raise self.exception
        if self.fail:
            raise WebSearchError("mock failure")
        return self.results[:max_results]


def source(url: str, title: str = "AI infra market report") -> Dict[str, Any]:
    return {
        "title": title,
        "url": url,
        "domain": url.split("/")[2],
        "snippet": "market entry signal",
        "published_at": None,
        "accessed_at": "2026-07-14T00:00:00+00:00",
        "query": "q",
        "provider": "mock",
    }


def tiny_decision_graph(assessments: List[Dict[str, Any]]) -> Dict[str, Any]:
    return {
        "nodes": [
            {
                "id": "node_l2_ai_server",
                "name": "AI服务器",
                "type": "IndustryNode",
                "layer": "中游设施层",
                "node_l1": "服务器与整机集成",
                "node_l2": "AI服务器",
                "node_l3": "",
                "segment": "AI服务器",
                "summary": "AI服务器整机集成环节",
                "evidence_ids": ["ev_1", "ev_2", "ev_3"],
            }
        ],
        "edges": [],
        "evidence": [
            {"id": "ev_1", "title": "AI server market", "summary": "AI服务器市场增长"},
            {"id": "ev_2", "title": "AI server vendors", "summary": "服务器厂商竞争"},
            {"id": "ev_3", "title": "AI server supply", "summary": "上游芯片供给影响交付"},
        ],
        "assessments": assessments,
    }


def assessment(
    item_id: str,
    assessment_type: str,
    evidence_ids: Optional[List[str]] = None,
    target: str = "node_l2_ai_server",
    score: int = 3,
) -> Dict[str, Any]:
    return {
        "id": item_id,
        "assessment_id": item_id,
        "target_entity_id": target,
        "type": assessment_type,
        "assessment_type": assessment_type,
        "value_level": "中",
        "score": score,
        "summary": f"{assessment_type} assessment",
        "basis": "基于已有证据形成的测试判断。",
        "evidence_ids": evidence_ids if evidence_ids is not None else ["ev_1"],
    }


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
                source("https://example.com/report"),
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
        self.assertTrue(any(item.get("error_type") == "WebSearchError" for item in result["web_search"]["attempts"]))

    def test_graph_web_fallback_provider_runs_after_first_failure(self) -> None:
        first = RecordingProvider(fail=True)
        second = RecordingProvider(
            [
                source("https://example.com/ai-server", "AI server market"),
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

    def test_graph_web_brave_success_skips_fallback(self) -> None:
        brave = RecordingProvider(
            [source(f"https://example.com/brave-{index}") for index in range(3)],
            name="brave",
        )
        fallback = RecordingProvider([source("https://example.com/fallback")], name="duckduckgo_lite")

        result = analyze_market_entry(
            self.graph,
            DecisionRequestData(question="AI 基建新进入者应该进入哪个环节？", retrieval_mode="graph_web"),
            web_provider=WebSearchProviderChain([brave, fallback]),
        )

        self.assertEqual(result["retrieval_mode_used"], "graph_web")
        self.assertEqual(len(result["web_sources"]), 3)
        self.assertGreater(len(brave.calls), 0)
        self.assertEqual(fallback.calls, [])

    def test_graph_web_brave_timeout_uses_successful_fallback(self) -> None:
        brave = RecordingProvider(exception=TimeoutError("mock timeout"), name="brave")
        fallback = RecordingProvider([source("https://example.com/fallback")], name="duckduckgo_lite")

        result = analyze_market_entry(
            self.graph,
            DecisionRequestData(question="AI 基建新进入者应该进入哪个环节？", retrieval_mode="graph_web"),
            web_provider=WebSearchProviderChain([brave, fallback]),
        )

        self.assertEqual(result["retrieval_mode_used"], "graph_web")
        self.assertEqual(result["web_sources"][0]["url"], "https://example.com/fallback")
        self.assertTrue(any(item["status"] == "timeout" for item in result["web_search"]["attempts"]))

    def test_graph_web_all_providers_fail_degrades_without_raising(self) -> None:
        provider = WebSearchProviderChain(
            [
                RecordingProvider(fail=True, name="brave"),
                RecordingProvider(fail=True, name="duckduckgo_lite"),
                RecordingProvider(fail=True, name="wikipedia_zh"),
            ]
        )

        result = analyze_market_entry(
            self.graph,
            DecisionRequestData(question="AI 基建新进入者应该进入哪个环节？", retrieval_mode="graph_web"),
            web_provider=provider,
        )

        self.assertEqual(result["retrieval_mode_used"], "graph_only")
        self.assertEqual(result["web_sources"], [])
        self.assertEqual(result["web_search"]["source_count"], 0)

    def test_fallback_runs_concurrently(self) -> None:
        brave = RecordingProvider(results=[], name="brave")
        slow_empty = RecordingProvider(results=[], name="wikipedia_zh", delay_seconds=0.2)
        slow_success = RecordingProvider(
            [source("https://example.com/concurrent")],
            name="duckduckgo_lite",
            delay_seconds=0.2,
        )
        provider = WebSearchProviderChain([brave, slow_empty, slow_success])

        start = time.monotonic()
        result = provider.search_many(["q"], max_results=5, min_results=3, total_timeout_seconds=2)
        elapsed = time.monotonic() - start

        self.assertLess(elapsed, 0.35)
        self.assertEqual(result.sources[0]["url"], "https://example.com/concurrent")

    def test_global_search_budget_returns_before_slow_fallbacks_finish(self) -> None:
        brave = RecordingProvider(results=[], name="brave")
        slow = RecordingProvider([source("https://example.com/slow")], name="duckduckgo_lite", delay_seconds=1)
        provider = WebSearchProviderChain([brave, slow])

        start = time.monotonic()
        result = provider.search_many(["q"], max_results=5, min_results=3, total_timeout_seconds=0.1)
        elapsed = time.monotonic() - start

        self.assertLess(elapsed, 0.5)
        self.assertTrue(result.timed_out)
        self.assertEqual(result.sources, [])

    def test_default_provider_skips_brave_without_api_key(self) -> None:
        with patch.dict("os.environ", {"BRAVE_SEARCH_API_KEY": ""}):
            provider = get_default_web_search_provider()

        provider_names = [getattr(item, "name", "") for item in provider.providers]
        self.assertNotIn("brave", provider_names)
        self.assertEqual(provider_names[:3], ["duckduckgo_lite", "wikipedia", "wikipedia"])

    def test_web_search_dedupes_urls(self) -> None:
        provider = RecordingProvider(
            [
                source("https://example.com/dup", "first"),
                source("https://example.com/dup", "second"),
                source("https://example.com/unique", "unique"),
            ],
            name="brave",
        )

        result = analyze_market_entry(
            self.graph,
            DecisionRequestData(question="AI 基建新进入者应该进入哪个环节？", retrieval_mode="graph_web"),
            web_provider=WebSearchProviderChain([provider]),
        )

        self.assertEqual([item["url"] for item in result["web_sources"]], [
            "https://example.com/dup",
            "https://example.com/unique",
        ])

    def test_web_search_attempts_do_not_leak_api_key(self) -> None:
        secret = "secret-brave-key"
        provider = RecordingProvider(exception=WebSearchError(f"bad key {secret}"), name="brave")
        with patch.dict("os.environ", {"BRAVE_SEARCH_API_KEY": secret}):
            result = analyze_market_entry(
                self.graph,
                DecisionRequestData(question="AI 基建新进入者应该进入哪个环节？", retrieval_mode="graph_web"),
                web_provider=WebSearchProviderChain([provider]),
            )

        rendered = str(result["web_search"]["attempts"]) + " ".join(result["limitations"])
        self.assertNotIn(secret, rendered)
        self.assertIn("[redacted]", rendered)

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

    def test_complete_candidate_assessments_raise_confidence(self) -> None:
        result = analyze_market_entry(
            tiny_decision_graph(
                [
                    assessment("a1", "利润池"),
                    assessment("a2", "控制点强度"),
                    assessment("a3", "进入壁垒"),
                    assessment("a4", "风险水平"),
                ]
            ),
            DecisionRequestData(
                question="元鉴神州定位AI芯片和服务器，应该进入哪个环节？",
                constraints={"company_capabilities": ["芯片设计"], "budget_level": "medium"},
            ),
        )

        self.assertEqual(result["recommendation"]["target_id"], "node_l2_ai_server")
        self.assertEqual(result["confidence"]["level"], "medium")
        self.assertEqual(result["confidence_breakdown"]["missing_dimensions"], [])
        self.assertGreater(result["confidence"]["score"], 0.4)

    def test_missing_assessment_dimension_is_reported(self) -> None:
        result = analyze_market_entry(
            tiny_decision_graph(
                [
                    assessment("a1", "利润池"),
                    assessment("a2", "控制点强度"),
                    assessment("a4", "风险水平"),
                ]
            ),
            DecisionRequestData(question="元鉴神州定位AI芯片和服务器，应该进入哪个环节？"),
        )

        self.assertIn("entry_barriers", result["confidence_breakdown"]["missing_dimensions"])
        self.assertTrue(any("进入壁垒" in item for item in result["limitations"]))

    def test_legacy_assessment_type_aliases_are_grouped(self) -> None:
        result = analyze_market_entry(
            tiny_decision_graph(
                [
                    assessment("a1", "profit_pool"),
                    assessment("a2", "控制点分析"),
                    assessment("a3", "entry_barrier"),
                    assessment("a4", "risk_assessment"),
                ]
            ),
            DecisionRequestData(question="元鉴神州定位AI芯片和服务器，应该进入哪个环节？"),
        )

        self.assertEqual(result["confidence_breakdown"]["missing_dimensions"], [])
        self.assertEqual(set(result["trace"]["matched_assessment_ids"]), {"a1", "a2", "a3", "a4"})

    def test_assessment_target_must_match_candidate(self) -> None:
        result = analyze_market_entry(
            tiny_decision_graph(
                [
                    assessment("a1", "利润池", target="other_node"),
                    assessment("a2", "控制点强度"),
                ]
            ),
            DecisionRequestData(question="元鉴神州定位AI芯片和服务器，应该进入哪个环节？"),
        )

        self.assertNotIn("a1", result["trace"]["matched_assessment_ids"])
        self.assertIn("profit_pool", result["confidence_breakdown"]["missing_dimensions"])

    def test_invalid_assessment_evidence_is_not_counted_as_coverage(self) -> None:
        result = analyze_market_entry(
            tiny_decision_graph(
                [
                    assessment("a1", "利润池", evidence_ids=["missing_ev"]),
                    assessment("a2", "控制点强度"),
                    assessment("a3", "进入壁垒"),
                    assessment("a4", "风险水平"),
                ]
            ),
            DecisionRequestData(question="元鉴神州定位AI芯片和服务器，应该进入哪个环节？"),
        )

        self.assertNotIn("a1", result["trace"]["matched_assessment_ids"])
        self.assertIn("profit_pool", result["confidence_breakdown"]["missing_dimensions"])

    def test_web_success_does_not_make_missing_assessments_high_confidence(self) -> None:
        result = analyze_market_entry(
            tiny_decision_graph([]),
            DecisionRequestData(question="元鉴神州定位AI芯片和服务器，应该进入哪个环节？", retrieval_mode="graph_web"),
            web_provider=RecordingProvider([source("https://example.com/source")]),
        )

        self.assertEqual(result["retrieval_mode_used"], "graph_web")
        self.assertLess(result["confidence"]["score"], 0.75)
        self.assertIn("profit_pool", result["confidence_breakdown"]["missing_dimensions"])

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

    def test_api_frontend_payload_recommends_l2_ai_server(self) -> None:
        client = TestClient(app)
        payload = {
            "question": "元鉴神州是一家定位于AI芯片和服务器的企业，拥有芯片设计团队和渠道资源，可投入5000万元，希望3年内达到盈亏平衡，目标是增长。应该优先进入AI基建产业链的哪个环节？",
            "scenario": "market_entry",
            "retrieval_mode": "graph_only",
            "constraints": {
                "company_capabilities": [],
                "budget_level": "medium",
                "risk_preference": "balanced",
                "time_horizon": "medium",
            },
        }

        response = client.post("/api/decision-analysis", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["recommendation"]["target_id"], "node_l2_ai_server")
        self.assertEqual(data["recommendation"]["target_name"], "AI服务器")
        self.assertEqual(data["confidence"]["level"], "medium")
        self.assertEqual(data["confidence_breakdown"]["missing_dimensions"], [])

    def test_api_does_not_recommend_l3_monitoring_alerts_by_default(self) -> None:
        client = TestClient(app)
        payload = {
            "question": "元鉴神州是一家定位于AI芯片和服务器的企业，拥有芯片设计团队和渠道资源，可投入5000万元，希望3年内达到盈亏平衡，目标是增长。应该优先进入AI基建产业链的哪个环节？",
            "scenario": "market_entry",
            "retrieval_mode": "graph_only",
            "constraints": {
                "company_capabilities": ["软件开发", "系统集成"],
                "budget_level": "medium",
                "risk_preference": "balanced",
                "time_horizon": "medium",
            },
        }

        response = client.post("/api/decision-analysis", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertNotEqual(data["recommendation"]["target_id"], "node_l3_monitoring_alerts")
        self.assertTrue(all(not item.get("node_l3") for item in data["candidate_segments"]))


if __name__ == "__main__":
    unittest.main()
