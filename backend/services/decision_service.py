import json
import os
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Set

from backend.services.agent_service import (
    ANSWER_TYPES,
    calculate_business_value,
)
from backend.services.llm_client import (
    LLMJSONParseError,
    generate_structured_answer,
    is_llm_configured,
)
from backend.services.web_search import (
    WebSearchError,
    WebSearchProvider,
    WebSearchProviderChain,
    build_market_entry_search_queries,
    get_default_web_search_provider,
)


RETRIEVAL_MODES = {"graph_only", "graph_web"}
SCENARIO_MARKET_ENTRY = "market_entry"

ASSESSMENT_GROUPS = {
    "value_role": {"价值作用"},
    "profit_pool": {"利润池"},
    "control_points": {"控制点强度"},
    "market_opportunity": {"市场空间"},
    "entry_barriers": {"进入壁垒"},
    "domestic_substitution": {"国产替代机会"},
    "cooperation_value": {"合作价值"},
    "risks": {"风险水平"},
}

ASSESSMENT_TYPE_ALIASES = {
    "profit_pool": "利润池",
    "profit pool": "利润池",
    "利润池": "利润池",
    "利润池分析": "利润池",
    "control_point": "控制点强度",
    "control_points": "控制点强度",
    "control point": "控制点强度",
    "control points": "控制点强度",
    "控制点": "控制点强度",
    "控制点强度": "控制点强度",
    "控制点分析": "控制点强度",
    "entry_barrier": "进入壁垒",
    "entry_barriers": "进入壁垒",
    "entry barrier": "进入壁垒",
    "entry barriers": "进入壁垒",
    "barrier": "进入壁垒",
    "barriers": "进入壁垒",
    "进入壁垒": "进入壁垒",
    "准入壁垒": "进入壁垒",
    "壁垒": "进入壁垒",
    "risk": "风险水平",
    "risk_assessment": "风险水平",
    "risk analysis": "风险水平",
    "风险": "风险水平",
    "风险水平": "风险水平",
    "风险分析": "风险水平",
}

NON_ENTRY_NODE_L1 = {"客户与场景", "政策与标准", "资本与市场"}

DECISION_WEIGHTS = {
    "capability_fit": 0.35,
    "profit_pool": 0.15,
    "control_points": 0.10,
    "entry_barriers": -0.20,
    "upstream_dependency_risk": -0.10,
    "competition_risk": -0.15,
    "evidence_completeness": 0.15,
}

DIMENSION_LABELS = {
    "capability_fit": "企业能力匹配度",
    "profit_pool": "利润池吸引力",
    "control_points": "关键控制点",
    "entry_barriers": "进入壁垒",
    "upstream_dependency_risk": "上游依赖风险",
    "competition_risk": "竞争风险",
    "evidence_completeness": "证据完整度",
}

LEVEL_LABELS = {
    "high": "高",
    "medium": "中",
    "low": "低",
    "unknown": "数据不足",
}

CAPABILITY_KEYWORDS = {
    "软件开发": ["软件", "平台", "调度", "系统", "应用", "服务"],
    "系统集成": ["集成", "服务器", "整机", "方案", "部署", "平台"],
    "芯片设计": ["芯片", "GPU", "DCU", "CPU", "DPU", "HBM", "EDA", "加速"],
    "硬件制造": ["芯片", "服务器", "设备", "模块", "制造"],
    "渠道销售": ["客户", "服务", "解决方案", "渠道"],
    "运维服务": ["运维", "数据中心", "智算", "云算力", "平台"],
}


@dataclass
class DecisionRequestData:
    question: str
    scenario: str = SCENARIO_MARKET_ENTRY
    retrieval_mode: str = "graph_only"
    constraints: Optional[Dict[str, Any]] = None


def analyze_market_entry(
    graph: Dict[str, List[Dict[str, Any]]],
    request: DecisionRequestData,
    web_provider: Optional[WebSearchProvider] = None,
) -> Dict[str, Any]:
    question = request.question.strip()
    constraints = request.constraints or {}
    retrieval_mode = request.retrieval_mode.strip().lower() or "graph_only"
    if retrieval_mode not in RETRIEVAL_MODES:
        raise ValueError("retrieval_mode must be 'graph_only' or 'graph_web'")

    parsed_constraints = _parse_constraints(question, constraints)
    candidates = _rank_candidate_segments(graph, question, parsed_constraints)
    selected_candidates = candidates[:5]
    context = _build_decision_context(graph, selected_candidates)
    limitations = _build_limitations(selected_candidates, context)
    retrieval_mode_used = retrieval_mode
    web_sources: List[Dict[str, Any]] = []

    if retrieval_mode == "graph_web":
        provider = web_provider or get_default_web_search_provider()
        query_names = [item["name"] for item in selected_candidates]
        queries = build_market_entry_search_queries(limitations, query_names)[:5]
        web_search_result = _run_web_search(provider, queries)
        web_sources = web_search_result.get("sources", [])
        web_search_status = web_search_result.get("status", "degraded")
        web_search_timed_out = bool(web_search_result.get("timed_out"))
        provider_failures = _provider_failure_summaries(web_search_result.get("attempts", []))
        if web_sources:
            if web_search_status in {"partial", "timeout"} or provider_failures:
                limitations.append(
                    "部分外部检索 provider 失败或超时，已使用可用来源继续分析："
                    + "；".join(provider_failures[:2])
                )
        else:
            if web_search_timed_out:
                limitations.append("外部检索达到全局时间预算，已安全降级为基础模式：" + "；".join(provider_failures[:3]))
            elif provider_failures:
                limitations.append("外部检索全部失败，已安全降级为基础模式：" + "；".join(provider_failures[:3]))
            else:
                limitations.append("升级模式未检索到可用外部来源，未伪造 URL，回答退化为仅基于图谱。")
            retrieval_mode_used = "graph_only"
            web_sources = []
    else:
        web_search_result = {
            "status": "skipped",
            "sources": [],
            "attempts": [],
            "elapsed_ms": 0,
            "timed_out": False,
        }

    recommendation = _build_recommendation(selected_candidates)
    answer = _generate_decision_answer(
        question,
        request.scenario,
        parsed_constraints,
        selected_candidates,
        context,
        recommendation,
        web_sources if retrieval_mode_used == "graph_web" else [],
        limitations,
    )
    confidence = _build_confidence(selected_candidates, limitations, bool(web_sources))
    trace = _build_trace(selected_candidates, context)

    return {
        "question": question,
        "scenario": request.scenario or SCENARIO_MARKET_ENTRY,
        "retrieval_mode_requested": retrieval_mode,
        "retrieval_mode_used": retrieval_mode_used,
        "answer": answer,
        "decision_summary": recommendation.get("summary", ""),
        "industry_boundary": _industry_boundary(context["entities"]),
        "candidate_segments": selected_candidates,
        "candidate_entities": context["entities"],
        "relations": context["relations"],
        "evidence": context["evidence"],
        "web_sources": web_sources if retrieval_mode_used == "graph_web" else [],
        "web_search": {
            "status": web_search_result.get("status", "skipped"),
            "elapsed_ms": web_search_result.get("elapsed_ms", 0),
            "timed_out": web_search_result.get("timed_out", False),
            "source_count": len(web_sources) if retrieval_mode_used == "graph_web" else 0,
            "attempts": web_search_result.get("attempts", []),
        },
        "profit_pool": context["assessment_groups"]["profit_pool"],
        "control_points": context["assessment_groups"]["control_points"],
        "risk_factors": context["assessment_groups"]["risks"],
        "assumptions": _build_assumptions(parsed_constraints),
        "recommendation": recommendation,
        "next_actions": _build_next_actions(recommendation, limitations),
        "confidence": confidence,
        "confidence_breakdown": confidence.get("breakdown", {}),
        "limitations": limitations,
        "trace": trace,
    }


def _parse_constraints(question: str, constraints: Dict[str, Any]) -> Dict[str, Any]:
    capabilities = constraints.get("company_capabilities") or []
    if isinstance(capabilities, str):
        capabilities = [item.strip() for item in re.split(r"[;,，、]", capabilities) if item.strip()]
    capabilities = [str(item).strip() for item in capabilities if str(item).strip()]
    for label in CAPABILITY_KEYWORDS:
        if label in question and label not in capabilities:
            capabilities.append(label)
    if any(term in question for term in ["渠道资源", "渠道能力", "渠道销售", "销售渠道"]) and "渠道销售" not in capabilities:
        capabilities.append("渠道销售")
    return {
        "company_capabilities": capabilities,
        "budget_level": constraints.get("budget_level") or _infer_budget(question),
        "risk_preference": constraints.get("risk_preference") or _infer_risk_preference(question),
        "time_horizon": constraints.get("time_horizon") or "medium",
    }


def _infer_budget(question: str) -> str:
    if any(term in question for term in ["资金有限", "预算有限", "低预算"]):
        return "low"
    if any(term in question for term in ["预算中等", "中等预算"]):
        return "medium"
    if any(term in question for term in ["资金充足", "高预算"]):
        return "high"
    return "unknown"


def _infer_risk_preference(question: str) -> str:
    if any(term in question for term in ["保守", "低风险"]):
        return "conservative"
    if any(term in question for term in ["激进", "高风险"]):
        return "aggressive"
    return "balanced"


def _rank_candidate_segments(
    graph: Dict[str, List[Dict[str, Any]]],
    question: str,
    constraints: Dict[str, Any],
) -> List[Dict[str, Any]]:
    nodes = graph.get("nodes", [])
    assessment_map = _assessments_by_target(graph)
    segment_nodes = [
        node for node in nodes
        if node.get("type") == "IndustryNode"
        and (node.get("node_l2") or node.get("node_l3"))
        and _is_entry_candidate_node(node)
    ]
    question_hits = _matched_node_ids(nodes, question)
    candidates = []
    for node in segment_nodes:
        groups = _group_assessments(assessment_map.get(node["id"], []))
        evidence_ids = _segment_evidence_ids(graph, node, groups)
        dimensions = _score_dimensions(node, groups, evidence_ids, constraints, question_hits)
        known_scores = [item["score"] for item in dimensions.values() if item["score"] is not None]
        if not known_scores:
            continue
        weighted_total = 0.0
        weight_total = 0.0
        for key, detail in dimensions.items():
            score = detail["score"]
            if score is None:
                continue
            weight = DECISION_WEIGHTS[key]
            weighted_total += score * weight
            weight_total += abs(weight)
        final_score = round(max(0, min(100, weighted_total / weight_total))) if weight_total else 0
        final_score = _apply_new_entrant_adjustments(final_score, dimensions, node, constraints)
        if node["id"] in question_hits:
            final_score = min(100, final_score + 8)
        candidates.append(
            {
                "id": node["id"],
                "name": node.get("name") or node["id"],
                "layer": node.get("layer", ""),
                "segment": node.get("segment") or node.get("node_l2") or node.get("node_l3") or "",
                "node_l1": node.get("node_l1", ""),
                "node_l2": node.get("node_l2", ""),
                "node_l3": node.get("node_l3", ""),
                "summary": node.get("summary", ""),
                "score": final_score,
                "rank_basis": _rank_basis(dimensions),
                "dimension_scores": dimensions,
                "assessment_ids": _assessment_ids(groups),
                "evidence_ids": evidence_ids,
                "strengths": _candidate_strengths(dimensions),
                "risks": _candidate_risks(dimensions),
            }
        )
    return sorted(candidates, key=lambda item: (item["score"], len(item["evidence_ids"])), reverse=True)


def _score_dimensions(
    node: Dict[str, Any],
    groups: Dict[str, List[Dict[str, Any]]],
    evidence_ids: List[str],
    constraints: Dict[str, Any],
    question_hits: Set[str],
) -> Dict[str, Dict[str, Any]]:
    return {
        "capability_fit": _dimension(_capability_fit_score(node, constraints, question_hits), "企业能力与该环节的名称、层级和描述匹配。", []),
        "profit_pool": _assessment_dimension(groups["profit_pool"], positive=True),
        "control_points": _assessment_dimension(groups["control_points"], positive=True),
        "entry_barriers": _assessment_dimension(groups["entry_barriers"], positive=False),
        "upstream_dependency_risk": _dependency_risk_dimension(node, groups),
        "competition_risk": _assessment_dimension(groups["risks"], positive=False),
        "evidence_completeness": _dimension(min(100, len(evidence_ids) * 20) if evidence_ids else None, "按可追溯 evidence_id 数量估计证据完整度。", evidence_ids),
    }


def _is_entry_candidate_node(node: Dict[str, Any]) -> bool:
    if node.get("node_l1") in NON_ENTRY_NODE_L1:
        return False
    return bool(node.get("node_l2")) and not node.get("node_l3")


def _apply_new_entrant_adjustments(
    score: int,
    dimensions: Dict[str, Dict[str, Any]],
    node: Dict[str, Any],
    constraints: Dict[str, Any],
) -> int:
    adjusted = score
    text = " ".join(str(node.get(key, "")) for key in ["name", "summary", "layer", "node_l1", "node_l2", "node_l3"])
    capability_score = dimensions["capability_fit"]["score"]
    if capability_score is not None and capability_score < 55:
        adjusted -= 18
    if dimensions["entry_barriers"]["score"] is None and any(term in text for term in ["芯片", "GPU", "HBM", "CPU", "光模块"]):
        adjusted -= 12
    if constraints.get("budget_level") in {"low", "medium"} and any(term in text for term in ["芯片", "GPU", "HBM", "数据中心"]):
        adjusted -= 15
    if any(term in text for term in ["软件", "调度", "平台", "集成", "解决方案"]) and capability_score is not None and capability_score >= 70:
        adjusted += 10
    if constraints.get("risk_preference") == "aggressive" and capability_score is not None and capability_score >= 70:
        adjusted += 8
    if constraints.get("risk_preference") == "conservative":
        for key in ["upstream_dependency_risk", "competition_risk"]:
            risk_adjusted_score = dimensions[key]["score"]
            if risk_adjusted_score is not None and risk_adjusted_score < 55:
                adjusted -= 8
    return max(0, min(100, adjusted))


def _capability_fit_score(node: Dict[str, Any], constraints: Dict[str, Any], question_hits: Set[str]) -> Optional[int]:
    capabilities = constraints.get("company_capabilities") or []
    text = " ".join(str(node.get(key, "")) for key in ["name", "summary", "layer", "node_l1", "node_l2", "node_l3"])
    if not capabilities and node["id"] not in question_hits:
        return None
    score = 45 if capabilities else 55
    for capability in capabilities:
        for keyword in CAPABILITY_KEYWORDS.get(capability, [capability]):
            if keyword and keyword in text:
                score += 18
                break
    if node["id"] in question_hits:
        score += 15
    if constraints.get("budget_level") == "low" and any(term in text for term in ["芯片", "GPU", "HBM", "数据中心"]):
        score -= 20
    if constraints.get("budget_level") == "medium" and any(term in text for term in ["芯片", "GPU"]):
        score -= 12
    return max(0, min(100, score))


def _assessment_dimension(items: List[Dict[str, Any]], positive: bool) -> Dict[str, Any]:
    scores = [_assessment_score(item) for item in items]
    supported = [score for score in scores if score is not None]
    if not supported:
        return _dimension(None, "缺少该维度 assessment，标记为 unknown。", [])
    score = round(sum(supported) / len(supported))
    if not positive:
        score = 100 - score
    return _dimension(score, _summaries(items), _evidence_ids_for_items(items), _assessment_ids_for_items(items))


def _dependency_risk_dimension(node: Dict[str, Any], groups: Dict[str, List[Dict[str, Any]]]) -> Dict[str, Any]:
    text = " ".join(str(node.get(key, "")) for key in ["name", "summary", "layer", "node_l1", "node_l2", "node_l3"])
    base = 65
    if any(term in text for term in ["芯片", "GPU", "HBM", "光模块"]):
        base = 45
    if any(term in text for term in ["软件", "调度", "平台", "解决方案", "集成"]):
        base = 75
    risk_scores = [_assessment_score(item) for item in groups["risks"]]
    supported = [score for score in risk_scores if score is not None]
    if supported:
        base = round((base + (100 - sum(supported) / len(supported))) / 2)
    return _dimension(base, "结合环节属性和风险 assessment 估计上游依赖风险。", _evidence_ids_for_items(groups["risks"]), _assessment_ids_for_items(groups["risks"]))


def _dimension(score: Optional[int], basis: str, evidence_ids: List[str], assessment_ids: Optional[List[str]] = None) -> Dict[str, Any]:
    return {
        "score": score,
        "level": _score_level(score),
        "basis": basis or "数据不足。",
        "evidence_ids": evidence_ids,
        "assessment_ids": assessment_ids or [],
    }


def _score_level(score: Optional[int]) -> str:
    if score is None:
        return "unknown"
    if score >= 75:
        return "high"
    if score >= 55:
        return "medium"
    return "low"


def _assessment_score(item: Dict[str, Any]) -> Optional[int]:
    raw = item.get("score")
    try:
        score = float(raw)
    except (TypeError, ValueError):
        score = None
    if score is not None:
        if 0 <= score <= 5:
            return round(score * 20)
        if 0 <= score <= 100:
            return round(score)
    return {"低": 30, "中低": 45, "中": 60, "中高": 75, "高": 90}.get(str(item.get("value_level") or "").strip())


def _build_decision_context(graph: Dict[str, List[Dict[str, Any]]], candidates: List[Dict[str, Any]]) -> Dict[str, Any]:
    node_ids = {candidate["id"] for candidate in candidates}
    nodes_by_id = {node["id"]: node for node in graph.get("nodes", [])}
    relations = [
        edge for edge in graph.get("edges", [])
        if edge.get("source") in node_ids or edge.get("target") in node_ids
    ][:30]
    related_ids = set(node_ids)
    for edge in relations:
        related_ids.add(edge.get("source"))
        related_ids.add(edge.get("target"))
    entities = [nodes_by_id[item_id] for item_id in related_ids if item_id in nodes_by_id][:40]
    assessment_ids = {item for candidate in candidates for item in candidate.get("assessment_ids", [])}
    assessments = [item for item in graph.get("assessments", []) if item.get("id") in assessment_ids]
    evidence_ids = {item for candidate in candidates for item in candidate.get("evidence_ids", [])}
    for edge in relations:
        evidence_ids.update(edge.get("evidence_ids", []))
    evidence = [item for item in graph.get("evidence", []) if item.get("id") in evidence_ids][:30]
    return {
        "entities": entities,
        "relations": relations,
        "evidence": evidence,
        "assessments": assessments,
        "assessment_groups": _group_assessments(assessments),
    }


def _generate_decision_answer(
    question: str,
    scenario: str,
    constraints: Dict[str, Any],
    candidates: List[Dict[str, Any]],
    context: Dict[str, Any],
    recommendation: Dict[str, Any],
    web_sources: List[Dict[str, Any]],
    limitations: List[str],
) -> str:
    fallback = _fallback_answer(recommendation, candidates, context, web_sources, limitations)
    if not is_llm_configured():
        return fallback
    try:
        llm_result = generate_structured_answer(
            question,
            {
                "scenario": scenario,
                "constraints": constraints,
                "candidate_segments": candidates,
                "entities": context["entities"][:12],
                "relations": context["relations"][:12],
                "evidence": context["evidence"][:10],
                "assessments": context["assessments"][:16],
                "recommendation": recommendation,
                "web_sources": web_sources,
                "limitations": limitations,
                "strict_instruction": "只允许根据提供的结构化上下文回答，不得补充不存在的事实或 URL。",
                "output_json_schema": {"answer": "string"},
            },
        )
        answer = str(llm_result.get("answer") or "").strip()
        if recommendation.get("target_name") and recommendation["target_name"] not in answer[:120]:
            return fallback
        return answer or fallback
    except (LLMJSONParseError, Exception):
        return fallback


def _fallback_answer(
    recommendation: Dict[str, Any],
    candidates: List[Dict[str, Any]],
    context: Dict[str, Any],
    web_sources: List[Dict[str, Any]],
    limitations: List[str],
) -> str:
    if not recommendation:
        return "当前图谱数据不足，无法给出可靠的新进入环节建议。"
    lines = [
        f"建议优先关注：{recommendation.get('target_name')}。",
        f"核心理由：{recommendation.get('summary')}",
    ]
    if candidates:
        compare = "；".join(
            f"{item['name']}（{item['score']}分，"
            f"企业能力匹配度{_level_label(item['dimension_scores']['capability_fit']['level'])}，"
            f"利润池吸引力{_level_label(item['dimension_scores']['profit_pool']['level'])}，"
            f"进入壁垒{_level_label(item['dimension_scores']['entry_barriers']['level'])}）"
            for item in candidates[:3]
        )
        lines.append(f"候选对比：{compare}。")
    controls = context["assessment_groups"]["control_points"][:3]
    if controls:
        lines.append("关键控制点：" + "；".join(item.get("summary", "") for item in controls if item.get("summary")) + "。")
    risks = context["assessment_groups"]["risks"][:3]
    if risks:
        lines.append("主要风险：" + "；".join(item.get("summary", "") for item in risks if item.get("summary")) + "。")
    if web_sources:
        lines.append(f"外部补充：已检索 {len(web_sources)} 条来源，仅用于补充最新背景，图谱仍是决策骨架。")
    if limitations:
        lines.append("局限：" + "；".join(limitations[:3]) + "。")
    return "\n".join(lines)


def _build_recommendation(candidates: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not candidates:
        return {}
    top = candidates[0]
    return {
        "target_id": top["id"],
        "target_name": top["name"],
        "priority": "high" if top["score"] >= 75 else "medium" if top["score"] >= 55 else "low",
        "score": top["score"],
        "summary": f"{top['name']}在当前图谱中综合排序最高，主要依据为{_human_rank_basis(top['dimension_scores'])}。",
        "basis": _human_rank_basis(top["dimension_scores"]),
    }


def _build_next_actions(recommendation: Dict[str, Any], limitations: List[str]) -> List[str]:
    if not recommendation:
        return ["补充目标环节、竞争格局、客户需求、利润池和进入壁垒 assessments 后再决策。"]
    return [
        f"围绕 {recommendation['target_name']} 补充目标客户、交付能力和合作伙伴清单。",
        "验证推荐环节的利润池 assessment 是否有直接经济证据支撑。",
        "梳理上游依赖和关键控制点，形成进入前的资源缺口清单。",
        "针对局限项补充证据：" + (limitations[0] if limitations else "暂无优先缺口。"),
    ]


def _run_web_search(provider: WebSearchProvider, queries: List[str]) -> Dict[str, Any]:
    chain = provider if hasattr(provider, "search_many") else WebSearchProviderChain([provider])
    try:
        result = chain.search_many(queries, max_results=5)
    except (WebSearchError, Exception) as exc:
        return {
            "status": "degraded",
            "sources": [],
            "elapsed_ms": 0,
            "timed_out": False,
            "attempts": [
                {
                    "provider": getattr(provider, "name", provider.__class__.__name__),
                    "status": "error",
                    "result_count": 0,
                    "elapsed_ms": 0,
                    "error_type": exc.__class__.__name__,
                    "error": _safe_web_error(exc),
                }
            ],
        }
    return {
        "status": result.status,
        "sources": result.sources,
        "elapsed_ms": result.elapsed_ms,
        "timed_out": result.timed_out,
        "attempts": result.attempts,
    }


def _provider_failure_summaries(attempts: List[Dict[str, Any]]) -> List[str]:
    failures = []
    for item in attempts:
        status = item.get("status")
        if status not in {"timeout", "empty", "error"}:
            continue
        provider = item.get("provider", "provider")
        elapsed_ms = item.get("elapsed_ms", 0)
        error_type = item.get("error_type")
        if error_type:
            failures.append(f"{provider} {status} ({error_type}, {elapsed_ms}ms)")
        else:
            failures.append(f"{provider} {status} ({elapsed_ms}ms)")
    return failures


def _safe_web_error(error: BaseException) -> str:
    message = str(error)
    brave_key = os.getenv("BRAVE_SEARCH_API_KEY", "").strip()
    if brave_key:
        message = message.replace(brave_key, "[redacted]")
    return message[:240]


def _build_confidence(candidates: List[Dict[str, Any]], limitations: List[str], has_web_sources: bool) -> Dict[str, Any]:
    if not candidates:
        return {
            "level": "low",
            "score": 0.2,
            "basis": ["没有可排序候选环节。"],
            "breakdown": {
                "base": 0.2,
                "evidence": 0,
                "assessment": 0,
                "external_search": 0,
                "limitation_penalty": 0,
                "missing_dimensions": [],
                "final_score": 0.2,
            },
        }
    top = candidates[0]
    evidence_count = len(candidates[0].get("evidence_ids", []))
    assessment_count = len(candidates[0].get("assessment_ids", []))
    missing_dimensions = [
        key for key, value in top.get("dimension_scores", {}).items()
        if value.get("score") is None
    ]
    base = 0.35
    evidence_contribution = min(0.25, evidence_count * 0.03)
    assessment_contribution = min(0.25, assessment_count * 0.03)
    external_contribution = 0.05 if has_web_sources else 0
    limitation_penalty = min(0.20, len(limitations) * 0.04)
    score = base + evidence_contribution + assessment_contribution
    if has_web_sources:
        score += external_contribution
    if limitations:
        score -= limitation_penalty
    score = round(max(0.1, min(0.9, score)), 2)
    return {
        "level": "high" if score >= 0.75 else "medium" if score >= 0.5 else "low",
        "score": score,
        "basis": [
            f"候选环节 evidence_id 数量：{evidence_count}",
            f"候选环节 assessment_id 数量：{assessment_count}",
            f"缺失维度：{','.join(DIMENSION_LABELS.get(item, item) for item in missing_dimensions) or '无'}",
        ] + limitations[:2],
        "breakdown": {
            "base": base,
            "evidence": round(evidence_contribution, 2),
            "assessment": round(assessment_contribution, 2),
            "external_search": external_contribution,
            "limitation_penalty": round(limitation_penalty, 2),
            "missing_dimensions": missing_dimensions,
            "final_score": score,
        },
    }


def _build_limitations(candidates: List[Dict[str, Any]], context: Dict[str, Any]) -> List[str]:
    limitations = []
    if not candidates:
        return ["当前图谱没有足够的产业环节、assessment 或 evidence 来形成候选排序。"]
    for key, label in [
        ("profit_pool", "利润池"),
        ("control_points", "控制点"),
        ("entry_barriers", "进入壁垒"),
        ("risks", "风险"),
    ]:
        if not context["assessment_groups"][key]:
            limitations.append(f"缺少{label} assessment，不能对该维度形成强判断。")
    if not context["evidence"]:
        limitations.append("缺少可追溯 evidence，不能支撑关键结论。")
    unknown_dimensions = [
        key for key, value in candidates[0]["dimension_scores"].items() if value["score"] is None
    ]
    if unknown_dimensions:
        limitations.append(
            "推荐环节存在数据不足维度："
            + "、".join(DIMENSION_LABELS.get(item, item) for item in unknown_dimensions)
        )
    return limitations


def _build_assumptions(constraints: Dict[str, Any]) -> List[str]:
    assumptions = []
    if constraints.get("budget_level") == "unknown":
        assumptions.append("用户未提供明确预算，排序不把缺失预算默认视为高预算。")
    if not constraints.get("company_capabilities"):
        assumptions.append("用户未提供企业能力，能力匹配维度只使用问题文本中的显式线索。")
    return assumptions


def _build_trace(candidates: List[Dict[str, Any]], context: Dict[str, Any]) -> Dict[str, List[str]]:
    return {
        "matched_entity_ids": _dedupe([item.get("id") for item in context["entities"]]),
        "matched_relation_ids": _dedupe([item.get("id") for item in context["relations"]]),
        "matched_evidence_ids": _dedupe([item.get("id") for item in context["evidence"]]),
        "matched_assessment_ids": _dedupe([aid for item in candidates for aid in item.get("assessment_ids", [])]),
    }


def _industry_boundary(entities: List[Dict[str, Any]]) -> Dict[str, Any]:
    return {
        "industry": "AI基建",
        "layers": sorted({item.get("layer") for item in entities if item.get("layer")}),
        "segments": sorted({item.get("segment") or item.get("node_l2") for item in entities if item.get("segment") or item.get("node_l2")}),
        "entity_types": sorted({item.get("type") for item in entities if item.get("type")}),
    }


def _matched_node_ids(nodes: List[Dict[str, Any]], question: str) -> Set[str]:
    compact = re.sub(r"\s+", "", question.lower())
    return {
        node["id"] for node in nodes
        if node.get("name") and _node_name_matches_question(str(node["name"]), compact)
    }


def _node_name_matches_question(name: str, compact_question: str) -> bool:
    compact_name = re.sub(r"\s+", "", name.lower())
    if compact_name in compact_question:
        return True
    if compact_name.startswith("ai") and "ai" in compact_question:
        rest = compact_name[2:]
        if rest and rest in compact_question:
            return True
    return False


def _assessments_by_target(graph: Dict[str, List[Dict[str, Any]]]) -> Dict[str, List[Dict[str, Any]]]:
    result: Dict[str, List[Dict[str, Any]]] = {}
    valid_evidence_ids = {item.get("id") for item in graph.get("evidence", []) if item.get("id")}
    for item in graph.get("assessments", []):
        item_evidence_ids = set(item.get("evidence_ids", []))
        if item_evidence_ids and not item_evidence_ids.intersection(valid_evidence_ids):
            continue
        result.setdefault(item.get("target_entity_id", ""), []).append(item)
    return result


def _group_assessments(items: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    groups = {key: [] for key in ASSESSMENT_GROUPS}
    for item in items:
        normalized_type = _normalize_assessment_type(item.get("type") or item.get("assessment_type", ""))
        for key, types in ASSESSMENT_GROUPS.items():
            if normalized_type in types:
                groups[key].append(item)
    return groups


def _normalize_assessment_type(value: str) -> str:
    text = str(value or "").strip()
    return ASSESSMENT_TYPE_ALIASES.get(text, ASSESSMENT_TYPE_ALIASES.get(text.lower(), text))


def _segment_evidence_ids(graph: Dict[str, List[Dict[str, Any]]], node: Dict[str, Any], groups: Dict[str, List[Dict[str, Any]]]) -> List[str]:
    ids = list(node.get("evidence_ids", []))
    for group_items in groups.values():
        ids.extend(_evidence_ids_for_items(group_items))
    for edge in graph.get("edges", []):
        if edge.get("source") == node.get("id") or edge.get("target") == node.get("id"):
            ids.extend(edge.get("evidence_ids", []))
    return _dedupe(ids)


def _assessment_ids(groups: Dict[str, List[Dict[str, Any]]]) -> List[str]:
    return _dedupe(item.get("id") for items in groups.values() for item in items)


def _assessment_ids_for_items(items: List[Dict[str, Any]]) -> List[str]:
    return _dedupe(item.get("id") for item in items)


def _evidence_ids_for_items(items: List[Dict[str, Any]]) -> List[str]:
    return _dedupe(evidence_id for item in items for evidence_id in item.get("evidence_ids", []))


def _summaries(items: List[Dict[str, Any]]) -> str:
    return "；".join(item.get("summary", "") for item in items[:2] if item.get("summary")) or "assessment 存在但摘要不足。"


def _rank_basis(dimensions: Dict[str, Dict[str, Any]]) -> str:
    parts = []
    for key in ["capability_fit", "profit_pool", "control_points", "entry_barriers", "upstream_dependency_risk", "evidence_completeness"]:
        detail = dimensions[key]
        parts.append(f"{DIMENSION_LABELS.get(key, key)}{_level_label(detail['level'])}")
    return "，".join(parts)


def _human_rank_basis(dimensions: Dict[str, Dict[str, Any]]) -> str:
    return "，".join(
        f"{DIMENSION_LABELS.get(key, key)}为{_level_label(dimensions[key]['level'])}"
        for key in ["capability_fit", "profit_pool", "control_points", "entry_barriers", "upstream_dependency_risk", "evidence_completeness"]
        if key in dimensions
    )


def _level_label(level: str) -> str:
    return LEVEL_LABELS.get(level, level)


def _candidate_strengths(dimensions: Dict[str, Dict[str, Any]]) -> List[str]:
    labels = {"capability_fit": "能力匹配", "profit_pool": "利润池", "control_points": "控制点", "evidence_completeness": "证据完整度"}
    return [labels[key] for key, detail in dimensions.items() if key in labels and detail["score"] is not None and detail["score"] >= 70]


def _candidate_risks(dimensions: Dict[str, Dict[str, Any]]) -> List[str]:
    labels = {"entry_barriers": "进入壁垒", "upstream_dependency_risk": "上游依赖", "competition_risk": "风险水平"}
    return [labels[key] for key, detail in dimensions.items() if key in labels and detail["score"] is not None and detail["score"] < 55]


def _dedupe(values: Any) -> List[Any]:
    seen = set()
    result = []
    for value in values:
        if not value or value in seen:
            continue
        seen.add(value)
        result.append(value)
    return result


def _dedupe_sources(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    seen = set()
    result = []
    for item in items:
        url = item.get("url")
        if not url or url in seen:
            continue
        seen.add(url)
        result.append(item)
    return result
