import re
from typing import Any, Dict, List, Optional, Set

from backend.services.graph_analysis import get_analyzer
from backend.services.intent_service import analyze as analyze_intent
from backend.services.llm_client import generate_structured_answer, is_llm_configured
from backend.services.search_service import search_graph


ANSWER_TYPES = {
    "comprehensive": "综合产业分析",
    "business_value": "商业价值分析",
    "industry_structure": "industry_structure",
    "position": "entity_positioning",
    "relation": "relation_query",
    "evidence": "evidence_query",
    "profit": "profit_pool_analysis",
    "control": "control_point_analysis",
    "risk": "risk_analysis",
}

DOMAIN_TERMS = [
    "NVIDIA",
    "H100",
    "CUDA",
    "AI芯片",
    "GPU",
    "HBM",
    "AI服务器",
    "数据中心",
    "智算中心",
    "云算力",
    "大模型",
    "液冷",
    "浪潮信息",
    "利润池",
    "控制点",
    "进入壁垒",
    "风险",
    "上游基础层",
    "中游设施层",
    "下游服务层",
    "支撑生态层",
]

PROFIT_DIRECT_EVIDENCE_TARGETS = {"企业财务"}
PROFIT_DIRECT_KEYWORDS = {
    "营收",
    "营业收入",
    "收入",
    "净利润",
    "利润",
    "毛利",
    "毛利率",
    "营业利润",
    "利润率",
    "现金流",
    "自由现金流",
    "市场规模",
    "售价",
    "价格",
    "合同",
    "订单",
    "资本回报",
}
PROFIT_INDIRECT_KEYWORDS = {
    "市占",
    "份额",
    "增长",
    "出货",
    "需求",
    "采购",
    "供应",
    "规模",
    "议价",
    "集中",
}
PROFIT_WEAK_EVIDENCE_TARGETS = {"技术判断", "企业关系", "产业链划分"}
PROFIT_WEAK_KEYWORDS = {
    "算力",
    "显存",
    "适配",
    "峰值",
    "部署",
    "融资",
    "估值",
    "技术",
    "性能",
    "集群",
    "模型",
}

STOP_WORDS = {
    "ai",
    "的",
    "是",
    "在",
    "和",
    "与",
    "及",
    "中",
    "有哪些",
    "什么",
    "为什么",
    "如何",
    "属于",
    "处于",
    "环节",
    "产业链",
    "基建",
}

COMPREHENSIVE_TERMS = {
    "综合分析",
    "为什么重要",
    "竞争优势",
    "产业地位",
    "进入决策",
    "想进入",
    "进入AI",
    "进入 AI",
    "上下游依赖",
}
BUSINESS_VALUE_TERMS = {
    "商业价值",
    "产业价值",
    "价值作用",
    "投资价值",
    "商业前景",
    "未来价值",
    "发展前景",
    "值不值得进入",
    "值不值得投资",
    "值不值得布局",
    "是否值得做",
    "进入机会",
    "投资机会",
    "市场价值",
    "战略价值",
    "值得进入",
    "值得投资",
    "值得布局",
    "值得做",
    "ROI",
    "roi",
    "投资回报",
    "投资收益率",
    "市场份额",
}
INDUSTRY_BUSINESS_SCOPE_TERMS = {
    "AI基建产业链",
    "AI 基建产业链",
    "AI基建行业",
    "AI 基建行业",
    "整个产业链",
    "全产业链",
    "产业整体",
    "行业整体",
    "整体商业价值",
    "整体价值",
    "产业总体",
    "整个AI基建",
    "整个 AI 基建",
}
SEGMENT_SCOPE_TERMS = {"环节", "细分环节", "赛道", "板块"}
PRONOUN_CONTEXT_TERMS = {"它", "其", "该", "这个", "这"}
PROFIT_TERMS = {"利润池", "利润", "高利润", "赚钱", "毛利", "价值", "利润空间"}
CONTROL_TERMS = {"控制点", "卡点", "壁垒", "进入壁垒", "关键资源", "控制力"}
RISK_TERMS = {"风险", "不确定性", "约束"}
EVIDENCE_TERMS = {"证据", "依据", "来源", "支撑"}
RELATION_TERMS = {"上下游", "上游", "下游", "关系", "依赖", "供应"}
POSITION_TERMS = {"位置", "定位", "属于", "处于", "哪个环节"}
EXPLICIT_PROFIT_TERMS = {"利润池", "高利润", "利润", "毛利", "赚钱", "利润空间"}
INDUSTRY_STRUCTURE_TERMS = {
    "层级",
    "分层",
    "产业链结构",
    "产业结构",
    "上游",
    "中游",
    "下游",
    "支撑生态",
    "上游基础层",
    "中游设施层",
    "下游服务层",
}

PROFIT_ASSESSMENT_TYPES = {"利润池"}
VALUE_ROLE_ASSESSMENT_TYPES = {"价值作用"}
CONTROL_ASSESSMENT_TYPES = {"控制点强度"}
MARKET_OPPORTUNITY_ASSESSMENT_TYPES = {"市场空间"}
ENTRY_BARRIER_ASSESSMENT_TYPES = {"进入壁垒"}
DOMESTIC_SUBSTITUTION_ASSESSMENT_TYPES = {"国产替代机会"}
COOPERATION_VALUE_ASSESSMENT_TYPES = {"合作价值"}
RISK_ASSESSMENT_TYPES = {"风险水平"}
ASSESSMENT_TYPE_ALIASES = {
    "profit_pool": "利润池",
    "profit-pool": "利润池",
    "利润池": "利润池",
    "value_role": "价值作用",
    "价值作用": "价值作用",
    "control_point": "控制点强度",
    "control_points": "控制点强度",
    "控制点": "控制点强度",
    "控制点强度": "控制点强度",
    "entry_barrier": "进入壁垒",
    "进入壁垒": "进入壁垒",
    "risk": "风险水平",
    "风险": "风险水平",
    "风险水平": "风险水平",
    "market_opportunity": "市场空间",
    "市场机会": "市场空间",
    "市场空间": "市场空间",
    "domestic_substitution": "国产替代机会",
    "国产替代": "国产替代机会",
    "国产替代机会": "国产替代机会",
    "cooperation_value": "合作价值",
    "合作价值": "合作价值",
}

SIMPLE_CONTEXT_LIMITS = {
    "entities": 10,
    "relations": 12,
    "evidence": 8,
    "assessments": 4,
}
COMPREHENSIVE_CONTEXT_LIMITS = {
    "entities": 20,
    "relations": 20,
    "evidence": 15,
    "assessments": 8,
}

BUSINESS_VALUE_WEIGHTS = {
    "value_role": 0.20,
    "profit_pool": 0.25,
    "control_points": 0.20,
    "market_opportunity": 0.20,
    "cooperation_value": 0.10,
    "domestic_substitution": 0.10,
    "entry_barriers": 0.10,
}

BUSINESS_VALUE_DIMENSION_LABELS = {
    "value_role": "价值作用",
    "profit_pool": "利润池",
    "control_points": "控制点强度",
    "market_opportunity": "市场空间",
    "entry_barriers": "进入壁垒",
    "cooperation_value": "合作价值",
    "domestic_substitution": "国产替代机会",
    "risks": "风险水平",
}

CORE_BUSINESS_DIMENSIONS = ["value_role", "profit_pool", "control_points", "risks"]
AUX_BUSINESS_DIMENSIONS = [
    "market_opportunity",
    "entry_barriers",
    "cooperation_value",
    "domestic_substitution",
]
RISK_DEDUCTION_WEIGHT = 0.15

VALUE_LEVEL_SCORES = {
    "低": 30,
    "中低": 45,
    "中": 60,
    "中高": 75,
    "高": 90,
}


# LLM 意图 → 答案类型:意图识别成功时替代词表分类(_classify_question)。
INTENT_TO_ANSWER_TYPE = {
    "定位": ANSWER_TYPES["position"],
    "关系": ANSWER_TYPES["relation"],
    "影响": ANSWER_TYPES["comprehensive"],
    "商业价值": ANSWER_TYPES["business_value"],
    "利润池": ANSWER_TYPES["profit"],
    "控制点": ANSWER_TYPES["control"],
    "风险": ANSWER_TYPES["risk"],
    "证据": ANSWER_TYPES["evidence"],
    "结构": ANSWER_TYPES["industry_structure"],
    "综合": ANSWER_TYPES["comprehensive"],
}


def rule_agent_answer(
    graph: Dict[str, List[Dict[str, Any]]],
    question: str,
    intent: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    # 意图识别成功 → 用 LLM 判定的类型与链接实体;失败 → 回退词表分类(v1 行为)。
    if intent and intent.get("intent") in INTENT_TO_ANSWER_TYPE:
        answer_type = INTENT_TO_ANSWER_TYPE[intent["intent"]]
    else:
        answer_type = _classify_question(question)
    if answer_type == ANSWER_TYPES["industry_structure"]:
        return _industry_structure_answer(graph, question)

    nodes_by_id = _node_map(graph)
    linked_ids = _validated_intent_entity_ids(graph, question, (intent or {}).get("entity_ids") or [])
    linked_nodes = [nodes_by_id[i] for i in linked_ids if i in nodes_by_id]
    context = build_agent_context(
        graph,
        question,
        context_entity_id=linked_ids[0] if linked_ids else None,
        matched_entities=linked_nodes or None,
        answer_type=answer_type,
    )
    answer = _build_answer(
        answer_type,
        context["entities"],
        context["relations"],
        context["assessments"],
        context["value_role"],
        context["profit_pool"],
        context["control_points"],
        context["market_opportunity"],
        context["entry_barriers"],
        context["domestic_substitution"],
        context["cooperation_value"],
        context["risks"],
        context["business_value"],
    )

    expose_all_analysis = answer_type == ANSWER_TYPES["comprehensive"]
    expose_business = answer_type == ANSWER_TYPES["business_value"]
    expose_profit = expose_all_analysis or expose_business or answer_type == ANSWER_TYPES["profit"]
    expose_control = expose_all_analysis or expose_business or answer_type == ANSWER_TYPES["control"]
    expose_risk = expose_all_analysis or expose_business or answer_type == ANSWER_TYPES["risk"]
    return {
        "question": question,
        "answer_type": answer_type,
        "answer": answer,
        "industry_boundary": context["industry_boundary"],
        "entities": context["entities"],
        "relations": context["relations"],
        "evidence": context["evidence"],
        "assessments": context["assessments"],
        "value_role": context["value_role"] if expose_business else [],
        "profit_pool": context["profit_pool"] if expose_profit else [],
        "control_points": context["control_points"] if expose_control else [],
        "market_opportunity": context["market_opportunity"] if expose_profit else [],
        "entry_barriers": context["entry_barriers"] if expose_control else [],
        "domestic_substitution": context["domestic_substitution"] if expose_control else [],
        "cooperation_value": context["cooperation_value"] if expose_control else [],
        "risks": context["risks"] if expose_risk else [],
        "business_value": context["business_value"] if expose_business else None,
        "analysis_dimensions": _build_analysis_dimensions(context),
        "limitations": _build_limitations_for_context(context),
    }


def build_agent_context(
    graph: Dict[str, List[Dict[str, Any]]],
    question: str,
    context_entity_id: Optional[str] = None,
    matched_entities: Optional[List[Dict[str, Any]]] = None,
    answer_type: Optional[str] = None,
) -> Dict[str, Any]:
    keywords = _extract_keywords(question)
    nodes: List[Dict[str, Any]] = []
    relations: List[Dict[str, Any]] = []
    evidence: List[Dict[str, Any]] = []
    assessments: List[Dict[str, Any]] = []
    context_entity = None

    nodes_by_id = _node_map(graph)
    nodes.extend(_explicit_question_nodes(graph, question))
    if context_entity_id:
        context_entity = nodes_by_id.get(context_entity_id)
        if context_entity:
            nodes.append(context_entity)
    if matched_entities:
        nodes.extend(matched_entities)

    for keyword in keywords:
        result = search_graph(graph, keyword)
        nodes.extend(result.get("nodes", []))
        relations.extend(result.get("edges", []))
        evidence.extend(result.get("evidence", []))
        assessments.extend(result.get("assessments", []))

    focus_question = _focus_question_for_direct_match(question, nodes)
    nodes = _sort_nodes_for_question(focus_question, _dedupe_by_id(nodes))
    directly_matched_node_ids = _exact_question_node_ids(focus_question, nodes)
    direct_scope_nodes = [node for node in nodes if node.get("id") in directly_matched_node_ids]
    business_scope = (
        _resolve_business_value_scope(graph, question, context_entity, direct_scope_nodes)
        if answer_type == ANSWER_TYPES["business_value"]
        else {"scope": "default", "target_nodes": None, "assumption": ""}
    )
    if answer_type == ANSWER_TYPES["business_value"]:
        scope_targets = business_scope.get("target_nodes")
        if scope_targets is not None:
            primary_scope_nodes = list(scope_targets)
        elif business_scope.get("scope") == "industry":
            primary_scope_nodes = []
        else:
            primary_scope_nodes = []
    else:
        primary_scope_nodes = direct_scope_nodes[:1] or nodes[:1]
    primary_segment_nodes = _segment_nodes_for_entities(graph, primary_scope_nodes)
    primary_scope_node_ids = {node["id"] for node in primary_scope_nodes}
    primary_segment_ids = {node["id"] for node in primary_segment_nodes}
    relations = _dedupe_by_id(relations)
    evidence = _dedupe_by_id(evidence)
    assessments = _dedupe_by_id(assessments)

    inherited_segment_ids = {
        node_id for node_id in primary_segment_ids
        if node_id not in primary_scope_node_ids
    }
    nodes = _sort_nodes_for_question(focus_question, _dedupe_by_id(nodes + _segment_nodes_for_entities(graph, nodes)))
    node_ids = {node["id"] for node in nodes}
    related_relations = _related_relations(graph, node_ids)
    relations = _dedupe_by_id(relations + related_relations)
    nodes = _sort_nodes_for_question(focus_question, _dedupe_by_id(nodes + _expand_entities_from_relations(graph, [], relations)))
    new_segment_nodes = _segment_nodes_for_entities(graph, nodes)
    nodes = _sort_nodes_for_question(focus_question, _dedupe_by_id(nodes + new_segment_nodes))
    node_ids = {node["id"] for node in nodes}
    if answer_type == ANSWER_TYPES["business_value"] and business_scope.get("scope") == "industry":
        analysis_node_ids = _industry_business_node_ids(graph)
    elif answer_type == ANSWER_TYPES["business_value"] and business_scope.get("scope") == "unknown":
        analysis_node_ids = set()
    else:
        analysis_node_ids = primary_scope_node_ids | primary_segment_ids
    if not analysis_node_ids and not (
        answer_type == ANSWER_TYPES["business_value"] and business_scope.get("scope") in {"industry", "unknown"}
    ):
        analysis_node_ids = node_ids

    value_role = _select_assessments(graph, VALUE_ROLE_ASSESSMENT_TYPES, analysis_node_ids)
    profit_pool = _select_assessments(graph, PROFIT_ASSESSMENT_TYPES, analysis_node_ids)
    control_points = _select_assessments(graph, CONTROL_ASSESSMENT_TYPES, analysis_node_ids)
    market_opportunity = _select_assessments(graph, MARKET_OPPORTUNITY_ASSESSMENT_TYPES, analysis_node_ids)
    entry_barriers = _select_assessments(graph, ENTRY_BARRIER_ASSESSMENT_TYPES, analysis_node_ids)
    domestic_substitution = _select_assessments(graph, DOMESTIC_SUBSTITUTION_ASSESSMENT_TYPES, analysis_node_ids)
    cooperation_value = _select_assessments(graph, COOPERATION_VALUE_ASSESSMENT_TYPES, analysis_node_ids)
    risks = _select_assessments(graph, RISK_ASSESSMENT_TYPES, analysis_node_ids)

    if answer_type in {ANSWER_TYPES["profit"], ANSWER_TYPES["comprehensive"], ANSWER_TYPES["business_value"]}:
        assessments = _dedupe_by_id(assessments + profit_pool + market_opportunity)
    if answer_type in {ANSWER_TYPES["control"], ANSWER_TYPES["comprehensive"], ANSWER_TYPES["business_value"]}:
        assessments = _dedupe_by_id(
            assessments
            + control_points
            + entry_barriers
            + domestic_substitution
            + cooperation_value
        )
    if answer_type in {ANSWER_TYPES["risk"], ANSWER_TYPES["comprehensive"], ANSWER_TYPES["business_value"]}:
        assessments = _dedupe_by_id(assessments + risks)
    if answer_type == ANSWER_TYPES["business_value"]:
        assessments = _dedupe_by_id(assessments + value_role)
    if answer_type not in {
        ANSWER_TYPES["profit"],
        ANSWER_TYPES["control"],
        ANSWER_TYPES["risk"],
        ANSWER_TYPES["comprehensive"],
        ANSWER_TYPES["business_value"],
    }:
        scoped_assessments = [
            item for item in graph.get("assessments", [])
            if item.get("target_entity_id") in node_ids
        ]
        assessments = _dedupe_by_id(assessments + scoped_assessments)

    selected_assessments = _dedupe_by_id(
        assessments
        + value_role
        + profit_pool
        + control_points
        + market_opportunity
        + entry_barriers
        + domestic_substitution
        + cooperation_value
        + risks
    )
    scope_node_ids = primary_scope_node_ids or directly_matched_node_ids
    scope_segment_ids = inherited_segment_ids
    assessments = _annotate_assessments(graph, assessments, scope_node_ids, scope_segment_ids)
    value_role = _annotate_assessments(graph, value_role, scope_node_ids, scope_segment_ids)
    profit_pool = _annotate_assessments(graph, profit_pool, scope_node_ids, scope_segment_ids)
    profit_pool = _prepare_profit_pool_assessments(graph, profit_pool)
    control_points = _annotate_assessments(graph, control_points, scope_node_ids, scope_segment_ids)
    market_opportunity = _annotate_assessments(graph, market_opportunity, scope_node_ids, scope_segment_ids)
    entry_barriers = _annotate_assessments(graph, entry_barriers, scope_node_ids, scope_segment_ids)
    domestic_substitution = _annotate_assessments(graph, domestic_substitution, scope_node_ids, scope_segment_ids)
    cooperation_value = _annotate_assessments(graph, cooperation_value, scope_node_ids, scope_segment_ids)
    risks = _annotate_assessments(graph, risks, scope_node_ids, scope_segment_ids)
    if answer_type == ANSWER_TYPES["business_value"] and business_scope.get("scope") == "industry":
        business_value = _build_industry_business_value(
            graph,
            {
                "value_role": value_role,
                "profit_pool": profit_pool,
                "control_points": control_points,
                "market_opportunity": market_opportunity,
                "entry_barriers": entry_barriers,
                "domestic_substitution": domestic_substitution,
                "cooperation_value": cooperation_value,
                "risks": risks,
            },
        )
    elif answer_type == ANSWER_TYPES["business_value"] and business_scope.get("scope") == "unknown":
        business_value = _unknown_business_value()
    else:
        business_value = calculate_business_value(
            {
                "value_role": value_role,
                "profit_pool": profit_pool,
                "control_points": control_points,
                "market_opportunity": market_opportunity,
                "entry_barriers": entry_barriers,
                "domestic_substitution": domestic_substitution,
                "cooperation_value": cooperation_value,
                "risks": risks,
            },
            question_intent=answer_type or _classify_question(question),
            target_scope="entry" if _is_entry_intent(question) else "general",
        )
        if answer_type == ANSWER_TYPES["business_value"]:
            business_value = _apply_business_scope_metadata(business_value, business_scope)
    visible_profit_pool = (
        profit_pool
        if answer_type in {ANSWER_TYPES["profit"], ANSWER_TYPES["business_value"]}
        or (answer_type == ANSWER_TYPES["comprehensive"] and _is_explicit_profit_question(question))
        else []
    )

    evidence = _dedupe_by_id(
        evidence
        + _evidence_for_nodes(graph, nodes)
        + _evidence_for_relations(graph, relations)
        + _evidence_for_assessments(graph, assessments)
    )

    if answer_type == ANSWER_TYPES["business_value"] and business_scope.get("scope") == "industry":
        nodes = _sort_nodes_for_question(
            focus_question,
            _dedupe_by_id(_industry_business_nodes(graph) + nodes + _nodes_for_assessments(graph, assessments)),
        )
    elif answer_type == ANSWER_TYPES["business_value"] and business_scope.get("scope") == "unknown":
        nodes = []
    else:
        nodes = _sort_nodes_for_question(focus_question, _dedupe_by_id(nodes + _nodes_for_assessments(graph, assessments)))
    entities = _expand_entities_from_relations(graph, nodes, relations)
    entities = _sort_nodes_for_question(focus_question, entities)

    context = {
        "question": question,
        "context_entity": context_entity,
        "industry_boundary": _build_industry_boundary(entities),
        "entities": entities,
        "relations": relations,
        "evidence": evidence,
        "assessments": assessments,
        "value_role": value_role,
        "profit_pool": visible_profit_pool,
        "control_points": control_points,
        "market_opportunity": market_opportunity,
        "entry_barriers": entry_barriers,
        "domestic_substitution": domestic_substitution,
        "cooperation_value": cooperation_value,
        "risks": risks,
        "business_value": business_value,
        "business_value_scope": business_scope,
    }
    return _cap_context(context, answer_type or ANSWER_TYPES["position"])


def _validated_intent_entity_ids(
    graph: Dict[str, List[Dict[str, Any]]],
    question: str,
    entity_ids: List[str],
) -> List[str]:
    nodes_by_id = _node_map(graph)
    focus_question = _focus_question_for_direct_match(question, [nodes_by_id[i] for i in entity_ids if i in nodes_by_id])
    valid = []
    for node_id in entity_ids:
        node = nodes_by_id.get(node_id)
        if not node:
            continue
        if node_id in _exact_question_node_ids(focus_question, [node]):
            valid.append(node_id)
    return _dedupe_values(valid)


def _resolve_business_value_scope(
    graph: Dict[str, List[Dict[str, Any]]],
    question: str,
    context_entity: Optional[Dict[str, Any]],
    direct_scope_nodes: List[Dict[str, Any]],
) -> Dict[str, Any]:
    compact = re.sub(r"\s+", "", question)
    if _is_industry_business_scope(question):
        return {
            "scope": "industry",
            "target_nodes": _industry_business_nodes(graph),
            "target_name": "AI 基建产业链",
            "basis": "问题明确询问整个 AI 基建产业链或产业整体。",
            "explicit": True,
        }

    target = direct_scope_nodes[0] if direct_scope_nodes else context_entity
    if target:
        scope = "segment" if _is_segment_scope_question(question, target) else "entity"
        return {
            "scope": scope,
            "target_nodes": [target],
            "target_id": target.get("id"),
            "target_name": target.get("name"),
            "basis": "问题中明确出现分析主体。" if direct_scope_nodes else "问题使用当前上下文主体。",
            "explicit": bool(direct_scope_nodes),
        }

    if any(term in compact for term in PRONOUN_CONTEXT_TERMS) and not context_entity:
        return {
            "scope": "unknown",
            "target_nodes": [],
            "target_id": None,
            "target_name": "未指定对象",
            "basis": "问题使用指代词但没有可用上下文主体。",
            "explicit": False,
        }

    return {
        "scope": "unknown",
        "target_nodes": [],
        "target_id": None,
        "target_name": "未指定对象",
        "basis": "问题没有明确产业、环节或实体主体。",
        "explicit": False,
    }


def _is_industry_business_scope(question: str) -> bool:
    compact = re.sub(r"\s+", "", question)
    return any(re.sub(r"\s+", "", term) in compact for term in INDUSTRY_BUSINESS_SCOPE_TERMS)


def _is_segment_scope_question(question: str, target: Dict[str, Any]) -> bool:
    compact = re.sub(r"\s+", "", question)
    if not any(term in compact for term in SEGMENT_SCOPE_TERMS):
        return False
    return target.get("type") in {"IndustryNode", "IndustrySegment"}


def _industry_business_nodes(graph: Dict[str, List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    nodes = [
        node for node in graph.get("nodes", [])
        if node.get("type") in {"IndustryNode", "IndustrySegment"}
        and node.get("node_l2")
        and not node.get("node_l3")
    ]
    return _sort_nodes_for_question("AI 基建产业链", _dedupe_by_id(nodes))


def _industry_business_node_ids(graph: Dict[str, List[Dict[str, Any]]]) -> Set[str]:
    return {node["id"] for node in _industry_business_nodes(graph)}


def _build_industry_business_value(
    graph: Dict[str, List[Dict[str, Any]]],
    assessments: Dict[str, List[Dict[str, Any]]],
) -> Dict[str, Any]:
    nodes_by_id = _node_map(graph)
    industry_assessments = {
        key: [_as_industry_segment_assessment(item, nodes_by_id) for item in items]
        for key, items in assessments.items()
    }
    calculated = calculate_business_value(
        industry_assessments,
        question_intent=ANSWER_TYPES["business_value"],
        target_scope="general",
    )
    if not calculated:
        return {
            "scope": "industry",
            "target_id": None,
            "target_name": "AI 基建产业链",
            "score": None,
            "grade": "待验证",
            "confidence": "低",
            "summary": "当前图谱缺少足够产业级 assessment，无法形成稳定产业级商业价值判断。",
            "dimensions": {},
            "core_dimensions": [],
            "auxiliary_dimensions": [],
            "strengths": [],
            "risks": ["产业级 assessment 覆盖不足"],
            "recommendation": "请补充更多二级产业环节的价值、利润池、控制点、市场空间、进入壁垒和风险 assessment。",
            "inherited_from": [],
            "representative_segments": [],
            "evidence_ids": [],
            "assessment_count": 0,
            "evidence_count": 0,
            "limitations": "产业级分析不会默认选取单一节点代表全产业链。",
        }

    representative_segments = _representative_business_segments(graph, industry_assessments)
    calculated.update(
        {
            "scope": "industry",
            "target_id": None,
            "target_name": "AI 基建产业链",
            "summary": _industry_business_summary(calculated, representative_segments),
            "recommendation": (
                "AI 基建产业链具备多环节布局价值，但不同二级环节在利润池、控制点、进入壁垒和风险上差异明显，"
                "应按自身资源选择细分切入点。"
            ),
            "inherited_from": [],
            "representative_segments": representative_segments,
            "limitations": (
                "产业级结论基于多个二级产业环节的 assessments 汇总，不代表单一节点、企业或产品的财务估值；"
                "当前图谱仍可能存在部分环节 assessment 覆盖不足。"
            ),
        }
    )
    return calculated


def _as_industry_segment_assessment(item: Dict[str, Any], nodes_by_id: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    copied = dict(item)
    target_id = copied.get("target_entity_id")
    copied["scope"] = "segment"
    copied["inherited_from"] = target_id
    copied["inherited_from_name"] = nodes_by_id.get(target_id, {}).get("name") or target_id
    return copied


def _representative_business_segments(
    graph: Dict[str, List[Dict[str, Any]]],
    assessments: Dict[str, List[Dict[str, Any]]],
) -> List[Dict[str, Any]]:
    nodes_by_id = _node_map(graph)
    grouped: Dict[str, List[Dict[str, Any]]] = {}
    for items in assessments.values():
        for item in items:
            grouped.setdefault(item.get("target_entity_id", ""), []).append(item)

    representatives = []
    for target_id, items in grouped.items():
        node = nodes_by_id.get(target_id, {})
        scores = [_normalize_assessment_score(item) for item in items]
        supported = [score for score in scores if score is not None]
        representatives.append(
            {
                "id": target_id,
                "name": node.get("name") or target_id,
                "assessment_count": len(items),
                "average_score": round(sum(supported) / len(supported)) if supported else None,
                "assessment_types": _dedupe_values(item.get("type") or item.get("assessment_type") for item in items),
            }
        )
    return sorted(
        representatives,
        key=lambda item: (item["average_score"] is not None, item["average_score"] or 0, item["assessment_count"]),
        reverse=True,
    )[:8]


def _industry_business_summary(
    business_value: Dict[str, Any],
    representative_segments: List[Dict[str, Any]],
) -> str:
    names = "、".join(item["name"] for item in representative_segments[:5])
    grade = business_value.get("grade")
    score = business_value.get("score")
    score_text = f"综合评分约 {score}，等级 {grade}" if score is not None else f"综合等级 {grade}"
    return (
        f"AI 基建产业链{score_text}；该结论综合多个二级产业环节的 assessments，"
        f"代表性环节包括：{names or '当前图谱覆盖有限'}。"
    )


def _unknown_business_value() -> Dict[str, Any]:
    return {
        "scope": "unknown",
        "target_id": None,
        "target_name": "未指定对象",
        "score": None,
        "grade": "待明确",
        "confidence": "低",
        "summary": "问题未指定企业、产品、技术、产业环节或产业整体，未自动选择搜索结果节点。",
        "dimensions": {},
        "core_dimensions": [],
        "auxiliary_dimensions": [],
        "strengths": [],
        "risks": [],
        "recommendation": "请指定分析对象，例如某个企业、产品、技术、细分环节，或明确询问整个 AI 基建产业链。",
        "scope_assumption": "unknown",
        "inherited_from": [],
        "representative_segments": [],
        "evidence_ids": [],
        "assessment_count": 0,
        "evidence_count": 0,
        "limitations": "未静默使用检索排序第一的节点作为商业价值分析主体。",
    }


def _apply_business_scope_metadata(
    business_value: Optional[Dict[str, Any]],
    scope: Dict[str, Any],
) -> Optional[Dict[str, Any]]:
    if not business_value:
        return business_value
    resolved_scope = scope.get("scope")
    if resolved_scope in {"entity", "segment"}:
        business_value = dict(business_value)
        business_value["scope"] = resolved_scope
        business_value["target_id"] = scope.get("target_id")
        business_value["target_name"] = scope.get("target_name")
        if resolved_scope == "segment":
            business_value["summary"] = business_value.get("summary", "").replace("来源为节点直接评估", "来源为产业环节评估")
    return business_value


def deepseek_agent_answer(graph: Dict[str, List[Dict[str, Any]]], question: str) -> Dict[str, Any]:
    # v2 管道:LLM 意图识别(失败自动回退词表) → 意图驱动检索与暴露 → 图算子补上下文。
    intent = analyze_intent(question)
    rule_result = rule_agent_answer(graph, question, intent=intent)
    operator_context = _build_operator_context(question, intent)
    llm_context = _build_llm_context(rule_result, operator_context)
    llm_result = generate_structured_answer(question, llm_context)
    merged = _merge_deepseek_result(rule_result, llm_result)
    if intent:
        merged["intent"] = intent
    merged.update(operator_context)
    return merged


def _build_operator_context(
    question: str,
    intent: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    """按意图调用图算子,产出紧凑的补充上下文(几百 token 级,不塞完整节点)。

    - 关系 + 双主体 → NetworkX 关系链路
    - 影响 → 上下游多跳波及链
    任何失败静默返回空:图算子是增强,不是依赖。
    """
    if not intent:
        return {}
    extras: Dict[str, Any] = {}
    try:
        analyzer = get_analyzer()
        if intent["intent"] == "关系" and len(intent.get("pair_ids") or []) == 2:
            a, b = intent["pair_ids"]
            result = analyzer.find_paths(a, b, k=2)
            if result.get("ok") and result.get("paths"):
                def render_chain(steps: List[Dict[str, Any]]) -> str:
                    # 按真实边方向渲染箭头:A -[支撑]-> B 或 A <-[支撑]- B(华为云支撑华为,不是反过来)。
                    parts = []
                    for s in steps:
                        rel = s["relation_name"] or s["relation_type"]
                        arrow = f"-[{rel}]->" if s.get("direction") != "reverse" else f"<-[{rel}]-"
                        parts.append(f"{s['source']['name']} {arrow} ")
                    return "".join(parts) + steps[-1]["target"]["name"] if steps else ""

                extras["relation_paths"] = {
                    "source": result["source"]["name"],
                    "target": result["target"]["name"],
                    "paths": [
                        {"length": p["length"], "chain": render_chain(p["steps"])}
                        for p in result["paths"]
                    ],
                    "note": "由知识图谱最短路径算法得到的真实关系链路;箭头方向即真实业务方向,A <-[支撑]- B 表示 B 支撑 A。",
                }
        elif intent["intent"] == "影响" and intent.get("entity_ids"):
            center = intent["entity_ids"][0]
            downstream = analyzer.trace(center, direction="downstream", depth=3)
            upstream = analyzer.trace(center, direction="upstream", depth=3)
            if downstream.get("ok"):

                def compact(levels: List[List[Dict[str, Any]]]) -> List[List[Dict[str, str]]]:
                    return [
                        [
                            {
                                "name": item["name"],
                                "relation": item["relation_name"] or item["relation_type"],
                                "via": item["via"],
                            }
                            for item in level
                        ]
                        for level in levels
                    ]

                extras["impact_scope"] = {
                    "center": downstream["node"]["name"],
                    "upstream_levels": compact(upstream.get("levels", [])),
                    "downstream_levels": compact(downstream.get("levels", [])),
                    "note": "由知识图谱沿业务关系(供给/生产/服务/支撑)多跳追溯得到;第 N 层表示 N 跳可达,via 表示经由谁传导。",
                }
    except Exception:
        return {}
    return extras


def calculate_business_value(
    assessments: Dict[str, List[Dict[str, Any]]],
    question_intent: str,
    target_scope: str,
) -> Optional[Dict[str, Any]]:
    dimensions: Dict[str, Dict[str, Any]] = {}
    weighted_score = 0.0
    weight_total = 0.0
    used_assessments: List[Dict[str, Any]] = []

    for key, weight in BUSINESS_VALUE_WEIGHTS.items():
        items = _preferred_scope_assessments(assessments.get(key, []))
        scores = [_normalize_assessment_score(item) for item in items]
        supported_scores = [score for score in scores if score is not None]
        supported = bool(supported_scores)
        average_score = round(sum(supported_scores) / len(supported_scores)) if supported_scores else None
        if average_score is not None:
            weighted_score += average_score * weight
            weight_total += weight
            used_assessments.extend(items)

        dimensions[key] = {
            "dimension_key": key,
            "label": BUSINESS_VALUE_DIMENSION_LABELS[key],
            "supported": supported,
            "score": average_score,
            "normalized_score": average_score,
            "weight": weight,
            "assessment_count": len(items),
            **_dimension_detail(key, items, average_score),
        }

    risk_items_for_dimension = _preferred_scope_assessments(assessments.get("risks", []))
    risk_scores = [_normalize_assessment_score(item) for item in risk_items_for_dimension]
    supported_risk_scores = [score for score in risk_scores if score is not None]
    risk_score = round(sum(supported_risk_scores) / len(supported_risk_scores)) if supported_risk_scores else None
    if risk_items_for_dimension:
        used_assessments.extend(risk_items_for_dimension)
    dimensions["risks"] = {
        "dimension_key": "risks",
        "label": BUSINESS_VALUE_DIMENSION_LABELS["risks"],
        "supported": bool(supported_risk_scores),
        "score": risk_score,
        "normalized_score": risk_score,
        "weight": -RISK_DEDUCTION_WEIGHT,
        "assessment_count": len(risk_items_for_dimension),
        **_dimension_detail("risks", risk_items_for_dimension, risk_score),
    }

    if not used_assessments or weight_total == 0:
        return None

    positive_score = weighted_score / weight_total
    risk_deduction = (risk_score or 0) * RISK_DEDUCTION_WEIGHT if risk_score is not None else 0
    score = max(0, min(100, round(positive_score - risk_deduction)))
    evidence_ids = _dedupe_values(
        evidence_id
        for item in used_assessments
        for evidence_id in item.get("evidence_ids", [])
    )
    inherited_from = _dedupe_values(
        item.get("inherited_from_name") or item.get("inherited_from")
        for item in used_assessments
        if item.get("scope") == "segment" and item.get("inherited_from")
    )
    direct_count = sum(1 for item in used_assessments if item.get("scope") == "entity")
    scope = "entity" if direct_count else "segment"
    confidence = _business_value_confidence(dimensions, evidence_ids)
    strengths = _business_value_strengths(dimensions)
    risk_items = _business_value_risks(dimensions)
    limitations = _business_value_limitations(
        dimensions,
        evidence_ids,
        scope,
        inherited_from,
        target_scope,
    )

    return {
        "score": score,
        "grade": _business_value_grade(score),
        "confidence": confidence,
        "summary": _business_value_summary(score, dimensions, scope, inherited_from),
        "dimensions": dimensions,
        "core_dimensions": [dimensions[key] for key in CORE_BUSINESS_DIMENSIONS if dimensions.get(key, {}).get("supported")],
        "auxiliary_dimensions": [dimensions[key] for key in AUX_BUSINESS_DIMENSIONS if dimensions.get(key, {}).get("supported")],
        "strengths": strengths,
        "risks": risk_items,
        "recommendation": _business_value_recommendation(score, confidence, target_scope, dimensions),
        "scope": scope,
        "inherited_from": inherited_from,
        "evidence_ids": evidence_ids,
        "assessment_count": len(_dedupe_by_id(used_assessments)),
        "evidence_count": len(evidence_ids),
        "limitations": limitations,
    }


def _classify_question(question: str) -> str:
    if _has_any(question, BUSINESS_VALUE_TERMS):
        return ANSWER_TYPES["business_value"]
    if _has_any(question, COMPREHENSIVE_TERMS):
        return ANSWER_TYPES["comprehensive"]
    if _has_any(question, PROFIT_TERMS):
        return ANSWER_TYPES["profit"]
    if _has_any(question, CONTROL_TERMS):
        return ANSWER_TYPES["control"]
    if _has_any(question, RISK_TERMS):
        return ANSWER_TYPES["risk"]
    if _has_any(question, EVIDENCE_TERMS):
        return ANSWER_TYPES["evidence"]
    if _has_any(question, INDUSTRY_STRUCTURE_TERMS) and not _has_any(question, RELATION_TERMS):
        return ANSWER_TYPES["industry_structure"]
    if _has_any(question, RELATION_TERMS):
        return ANSWER_TYPES["relation"]
    if _has_any(question, POSITION_TERMS):
        return ANSWER_TYPES["position"]
    return ANSWER_TYPES["position"]


def _extract_keywords(question: str) -> List[str]:
    tokens = re.findall(r"[A-Za-z0-9_]+|[\u4e00-\u9fff]{2,}", question)
    keywords = []
    for token in tokens:
        normalized = token.lower()
        if normalized not in STOP_WORDS and len(token) <= 14 and token not in keywords:
            keywords.append(token)

    compact_question = re.sub(r"\s+", "", question.lower())
    for term in DOMAIN_TERMS:
        if term.lower() in compact_question and term not in keywords:
            keywords.append(term)
    return keywords or [question]


def _has_any(question: str, terms: Set[str]) -> bool:
    return any(term in question for term in terms)


def _is_entry_intent(question: str) -> bool:
    return any(term in question for term in ["值不值得进入", "值得进入", "进入机会", "是否值得做", "想进入", "进入决策"])


def _is_explicit_profit_question(question: str) -> bool:
    return _has_any(question, EXPLICIT_PROFIT_TERMS)


def _normalize_assessment_score(assessment: Dict[str, Any]) -> Optional[int]:
    raw_score = assessment.get("score")
    try:
        score = float(raw_score)
    except (TypeError, ValueError):
        score = None

    if score is not None:
        if 0 <= score <= 5:
            return round(score * 20)
        if 0 <= score <= 100:
            return round(score)

    value_level = str(assessment.get("value_level") or "").strip()
    return VALUE_LEVEL_SCORES.get(value_level)


def _dimension_summary(items: List[Dict[str, Any]]) -> str:
    for item in items:
        if item.get("summary"):
            return str(item["summary"])
    return ""


def _preferred_scope_assessments(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    scoped = [item for item in items if item.get("scope") in {"entity", "segment"}]
    direct = [item for item in scoped if item.get("scope") == "entity"]
    return direct or [item for item in scoped if item.get("scope") == "segment"]


def _dimension_detail(
    dimension_key: str,
    items: List[Dict[str, Any]],
    normalized_score: Optional[int],
) -> Dict[str, Any]:
    evidence_ids = _dedupe_values(
        evidence_id for item in items for evidence_id in item.get("evidence_ids", [])
    )
    assessment_ids = _dedupe_values(item.get("id") for item in items)
    inherited_from = _dedupe_values(
        item.get("inherited_from_name") or item.get("inherited_from")
        for item in items
        if item.get("scope") == "segment" and item.get("inherited_from")
    )
    scopes = {item.get("scope") for item in items if item.get("scope")}
    if "entity" in scopes:
        source_scope = "entity"
    elif "segment" in scopes:
        source_scope = "segment"
    else:
        source_scope = "missing"
    return {
        "value_level": _aggregate_value_level(items, normalized_score),
        "summary": _dimension_summary(items),
        "basis": _dimension_basis(items),
        "assessment_ids": assessment_ids,
        "evidence_ids": evidence_ids,
        "evidence_count": len(evidence_ids),
        "source_scope": source_scope,
        "inherited_from": inherited_from,
        "status": _dimension_status(dimension_key, items, evidence_ids),
        "limitations": _dimension_limitations(dimension_key, items, source_scope, evidence_ids),
    }


def _dimension_basis(items: List[Dict[str, Any]]) -> str:
    for item in items:
        if item.get("basis"):
            return str(item["basis"])
    return ""


def _aggregate_value_level(items: List[Dict[str, Any]], normalized_score: Optional[int]) -> str:
    for item in items:
        if item.get("display_value_level"):
            return str(item["display_value_level"])
        if item.get("value_level"):
            return str(item["value_level"])
    if normalized_score is None:
        return "待验证"
    if normalized_score >= 85:
        return "高"
    if normalized_score >= 70:
        return "中高"
    if normalized_score >= 55:
        return "中"
    if normalized_score >= 40:
        return "中低"
    return "低"


def _dimension_status(dimension_key: str, items: List[Dict[str, Any]], evidence_ids: List[str]) -> str:
    if not items:
        return "待验证"
    if dimension_key == "profit_pool":
        statuses = [str(item.get("status") or "") for item in items if item.get("status")]
        if "已验证" in statuses:
            return "已验证"
        if "初步判断" in statuses:
            return "初步判断"
        if "候选利润池" in statuses:
            return "候选利润池"
        return "待验证"
    if evidence_ids and any(item.get("scope") == "entity" for item in items):
        return "已验证"
    return "初步判断"


def _dimension_limitations(
    dimension_key: str,
    items: List[Dict[str, Any]],
    source_scope: str,
    evidence_ids: List[str],
) -> str:
    if not items:
        return f"缺少{BUSINESS_VALUE_DIMENSION_LABELS.get(dimension_key, '该维度')} assessment，未生成默认结论。"
    notes = []
    if source_scope == "segment":
        notes.append("该维度来自产业环节继承评估，不是目标节点直接结论。")
    if not evidence_ids:
        notes.append("该维度缺少可追溯 evidence_id，需补充证据。")
    if dimension_key == "profit_pool":
        notes.extend(str(item.get("limitations")) for item in items if item.get("limitations"))
    return " ".join(notes)


def _dedupe_values(values: Any) -> List[Any]:
    seen = set()
    result = []
    for value in values:
        if not value or value in seen:
            continue
        seen.add(value)
        result.append(value)
    return result


def _business_value_grade(score: int) -> str:
    if score >= 85:
        return "A"
    if score >= 70:
        return "B"
    if score >= 55:
        return "C"
    if score >= 40:
        return "D"
    return "E"


def _business_value_confidence(
    dimensions: Dict[str, Dict[str, Any]],
    evidence_ids: List[str],
) -> str:
    supported_dimensions = sum(1 for item in dimensions.values() if item.get("supported"))
    if supported_dimensions >= 5 and len(evidence_ids) >= 6:
        return "高"
    if supported_dimensions >= 3 and len(evidence_ids) >= 3:
        return "中"
    return "低"


def _business_value_strengths(dimensions: Dict[str, Dict[str, Any]]) -> List[str]:
    strengths = []
    for key in ["value_role", "profit_pool", "control_points", "market_opportunity", "cooperation_value", "domestic_substitution"]:
        item = dimensions.get(key, {})
        if item.get("supported") and (item.get("score") or 0) >= 70:
            strengths.append(f"{item.get('label')}较强")
    return strengths[:5]


def _business_value_risks(dimensions: Dict[str, Dict[str, Any]]) -> List[str]:
    risks = []
    risk_score = dimensions.get("risks", {}).get("score")
    if risk_score is not None and risk_score >= 60:
        risks.append("风险水平需要重点关注")
    entry_score = dimensions.get("entry_barriers", {}).get("score")
    if entry_score is not None and entry_score >= 70:
        risks.append("进入壁垒较高，新进入者需要资源和生态基础")
    return risks[:4]


def _business_value_summary(
    score: int,
    dimensions: Dict[str, Dict[str, Any]],
    scope: str,
    inherited_from: List[str],
) -> str:
    grade = _business_value_grade(score)
    supported = [
        dimensions[key].get("label")
        for key in CORE_BUSINESS_DIMENSIONS + AUX_BUSINESS_DIMENSIONS
        if dimensions.get(key, {}).get("supported")
    ][:4]
    scope_text = "节点直接评估" if scope == "entity" else "产业环节继承评估"
    source_text = f"，继承自 {'、'.join(inherited_from)}" if inherited_from else ""
    return f"商业价值综合评分为 {score}，等级 {grade}；主要依据 {', '.join(supported) or '有限 assessment'}，来源为{scope_text}{source_text}。"


def _business_value_recommendation(
    score: int,
    confidence: str,
    target_scope: str,
    dimensions: Dict[str, Dict[str, Any]],
) -> str:
    entry_score = dimensions.get("entry_barriers", {}).get("score")
    if target_scope == "entry" and entry_score is not None and entry_score >= 80:
        return "不建议无基础团队直接进入；更适合具备技术、供应链或客户资源的主体以合作方式切入。"
    if score >= 70 and confidence in {"中", "高"}:
        return "具备布局价值，但应结合自身资源选择细分切入点，并持续验证证据和 assessment 覆盖范围。"
    if score >= 55:
        return "存在观察和试点价值，建议先补充市场、客户和财务证据后再做进入或投资决策。"
    return "当前结构化证据不足或风险约束较强，不宜仅基于现有图谱作进入或投资决策。"


def _business_value_limitations(
    dimensions: Dict[str, Dict[str, Any]],
    evidence_ids: List[str],
    scope: str,
    inherited_from: List[str],
    target_scope: str,
) -> str:
    unsupported = [
        item.get("label")
        for item in dimensions.values()
        if not item.get("supported")
    ]
    notes = ["商业价值评分由后端基于已有 assessments 计算，DeepSeek 仅负责语言组织。"]
    if unsupported:
        notes.append(f"缺少 {'、'.join(unsupported[:4])} 等维度的直接 assessment，未默认高分。")
    if not evidence_ids:
        notes.append("当前没有匹配到 assessment 引用证据，置信度降低。")
    if scope == "segment" and inherited_from:
        notes.append(f"当前商业价值来自产业环节整体评估，继承自 {'、'.join(inherited_from)}，不是目标节点单独财务分析。")
    if target_scope == "entry":
        notes.append("该问题涉及进入决策，进入壁垒越高会降低进入建议。")
    return " ".join(notes)


def _dedupe_by_id(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    seen = set()
    result = []
    for item in items:
        item_id = item.get("id")
        if item_id and item_id not in seen:
            seen.add(item_id)
            result.append(item)
    return result


def _limit_by_id(items: List[Dict[str, Any]], limit: int) -> List[Dict[str, Any]]:
    return _dedupe_by_id(items)[:limit]


def _cap_context(context: Dict[str, Any], answer_type: str) -> Dict[str, Any]:
    limits = (
        COMPREHENSIVE_CONTEXT_LIMITS
        if answer_type in {ANSWER_TYPES["comprehensive"], ANSWER_TYPES["business_value"]}
        else SIMPLE_CONTEXT_LIMITS
    )
    capped = dict(context)
    capped["entities"] = _limit_by_id(context.get("entities", []), limits["entities"])
    entity_ids = {item.get("id") for item in capped["entities"]}

    scoped_relations = [
        item for item in context.get("relations", [])
        if item.get("source") in entity_ids or item.get("target") in entity_ids
    ]
    capped["relations"] = _limit_by_id(scoped_relations or context.get("relations", []), limits["relations"])

    if answer_type == ANSWER_TYPES["profit"]:
        assessment_priority = context.get("profit_pool", []) + context.get("market_opportunity", [])
    elif answer_type == ANSWER_TYPES["control"]:
        assessment_priority = (
            context.get("control_points", [])
            + context.get("entry_barriers", [])
            + context.get("domestic_substitution", [])
            + context.get("cooperation_value", [])
        )
    elif answer_type == ANSWER_TYPES["risk"]:
        assessment_priority = context.get("risks", [])
    else:
        assessment_priority = (
            context.get("value_role", [])
            +
            context.get("profit_pool", [])
            + context.get("control_points", [])
            + context.get("market_opportunity", [])
            + context.get("entry_barriers", [])
            + context.get("risks", [])
            + context.get("domestic_substitution", [])
            + context.get("cooperation_value", [])
        )
    priority_assessments = _dedupe_by_id(assessment_priority + context.get("assessments", []))
    # 名额竞争规则:被问实体的直评(scope=entity)优先于环节继承(scope=segment),
    # 否则继承修复后环节判断会把主实体自己的判断挤出名额(如问浪潮合作价值却被裁掉)。
    priority_assessments.sort(key=lambda item: 0 if item.get("scope") == "entity" else 1)
    capped["assessments"] = _limit_by_id(priority_assessments, limits["assessments"])
    kept_assessment_ids = {item.get("id") for item in capped["assessments"]}

    for key in [
        "profit_pool",
        "value_role",
        "control_points",
        "market_opportunity",
        "entry_barriers",
        "domestic_substitution",
        "cooperation_value",
        "risks",
    ]:
        capped[key] = [
            item for item in context.get(key, [])
            if item.get("id") in kept_assessment_ids
        ]

    priority_evidence_ids = []
    for assessment in capped["assessments"]:
        priority_evidence_ids.extend(assessment.get("evidence_ids", []))
    for relation in capped["relations"]:
        priority_evidence_ids.extend(relation.get("evidence_ids", []))
    for entity in capped["entities"]:
        priority_evidence_ids.extend(entity.get("evidence_ids", []))

    evidence_by_id = {item.get("id"): item for item in context.get("evidence", [])}
    priority_evidence = [
        evidence_by_id[evidence_id]
        for evidence_id in priority_evidence_ids
        if evidence_id in evidence_by_id
    ]
    capped["evidence"] = _limit_by_id(
        priority_evidence + context.get("evidence", []),
        limits["evidence"],
    )
    capped["industry_boundary"] = _build_industry_boundary(capped["entities"])
    return capped


def _sort_nodes_for_question(question: str, nodes: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    compact_question = re.sub(r"\s+", "", question).lower()

    def score(item: tuple[int, Dict[str, Any]]) -> tuple[int, int]:
        index, node = item
        name = (node.get("name") or "").lower()
        compact_name = re.sub(r"\s+", "", name)
        node_id = (node.get("id") or "").lower()
        total = 0
        if compact_name and compact_name in compact_question:
            total += 120
        for token in re.findall(r"[a-z0-9]+", f"{name} {node_id}"):
            if len(token) >= 2 and token in compact_question:
                total += 30
        if node.get("type") == "IndustrySegment":
            total -= 5
        return total, -index

    return [node for _, node in sorted(enumerate(nodes), key=score, reverse=True)]


def _explicit_question_nodes(
    graph: Dict[str, List[Dict[str, Any]]],
    question: str,
) -> List[Dict[str, Any]]:
    compact_question = re.sub(r"\s+", "", question).lower()
    lower_question = question.lower()
    matches = []
    for node in graph.get("nodes", []):
        raw_name = node.get("name") or ""
        compact_name = re.sub(r"\s+", "", raw_name.lower())
        if len(compact_name) >= 2 and compact_name in compact_question:
            matches.append(node)
            continue
        for token in re.findall(r"[A-Za-z0-9][A-Za-z0-9-]{2,}", f"{raw_name} {node.get('id') or ''}"):
            if any(char.isdigit() for char in token) and token.lower() in lower_question:
                matches.append(node)
                break
    return _sort_nodes_for_question(question, _dedupe_by_id(matches))


def _exact_question_node_ids(question: str, nodes: List[Dict[str, Any]]) -> Set[str]:
    compact_question = re.sub(r"\s+", "", question).lower()
    lower_question = question.lower()
    result = set()
    for node in nodes:
        raw_name = node.get("name") or ""
        compact_name = re.sub(r"\s+", "", raw_name.lower())
        if compact_name and compact_name in compact_question:
            result.add(node["id"])
            continue
        for token in re.findall(r"[A-Za-z0-9][A-Za-z0-9-]{2,}", f"{raw_name} {node.get('id') or ''}"):
            if any(char.isdigit() for char in token) and token.lower() in lower_question:
                result.add(node["id"])
                break
    return result


def _focus_question_for_direct_match(question: str, nodes: List[Dict[str, Any]]) -> str:
    parts = re.split(r"[：:]", question, maxsplit=1)
    if len(parts) != 2:
        return question
    tail = parts[1].strip()
    if tail and _exact_question_node_ids(tail, nodes):
        return tail
    return question


def _node_map(graph: Dict[str, List[Dict[str, Any]]]) -> Dict[str, Dict[str, Any]]:
    return {node["id"]: node for node in graph.get("nodes", [])}


def _related_relations(graph: Dict[str, List[Dict[str, Any]]], node_ids: Set[str]) -> List[Dict[str, Any]]:
    if not node_ids:
        return []
    return [
        edge for edge in graph.get("edges", [])
        if edge.get("source") in node_ids or edge.get("target") in node_ids
    ]


def _expand_entities_from_relations(
    graph: Dict[str, List[Dict[str, Any]]],
    nodes: List[Dict[str, Any]],
    relations: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    nodes_by_id = _node_map(graph)
    expanded = list(nodes)
    for relation in relations:
        for node_id in [relation.get("source"), relation.get("target")]:
            node = nodes_by_id.get(node_id)
            if node:
                expanded.append(node)
    return _dedupe_by_id(expanded)


def _nodes_for_assessments(
    graph: Dict[str, List[Dict[str, Any]]],
    assessments: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    nodes_by_id = _node_map(graph)
    result = []
    for assessment in assessments:
        node = nodes_by_id.get(assessment.get("target_entity_id"))
        if node:
            result.append(node)
    return _dedupe_by_id(result)


def _segment_nodes_for_entities(
    graph: Dict[str, List[Dict[str, Any]]],
    nodes: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    if not nodes:
        return []
    # v3:实体的环节归属由 node_l3/node_l2 表达(取最细一级),segment 是兼容兜底;
    # 环节节点类型从 IndustrySegment 换成了 IndustryNode,两者都认。
    segment_names = set()
    for node in nodes:
        for key in ("node_l3", "node_l2", "segment"):
            value = (node.get(key) or "").strip()
            if value:
                segment_names.add(value)
                break
    if not segment_names:
        return []
    return [
        node for node in graph.get("nodes", [])
        if node.get("type") in {"IndustrySegment", "IndustryNode"}
        and (
            node.get("name") in segment_names
            or node.get("segment") in segment_names
            or node.get("node_l2") in segment_names
            or node.get("node_l3") in segment_names
            or node.get("id") in segment_names
        )
    ]


def _normalize_assessment_type(value: str) -> str:
    normalized = (value or "").strip()
    return ASSESSMENT_TYPE_ALIASES.get(normalized, normalized)


def _annotate_assessments(
    graph: Dict[str, List[Dict[str, Any]]],
    assessments: List[Dict[str, Any]],
    direct_node_ids: Set[str],
    inherited_segment_ids: Set[str],
) -> List[Dict[str, Any]]:
    nodes_by_id = _node_map(graph)
    annotated = []
    for item in assessments:
        target_id = item.get("target_entity_id")
        copied = dict(item)
        if target_id in inherited_segment_ids and target_id not in direct_node_ids:
            copied["scope"] = "segment"
            copied["inherited_from"] = target_id
            copied["inherited_from_name"] = nodes_by_id.get(target_id, {}).get("name") or target_id
        elif target_id in direct_node_ids:
            copied["scope"] = "entity"
        else:
            copied["scope"] = "related_entity"
        annotated.append(copied)
    return _dedupe_by_id(annotated)


def _prepare_profit_pool_assessments(
    graph: Dict[str, List[Dict[str, Any]]],
    assessments: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    evidence_by_id = {item.get("id"): item for item in graph.get("evidence", [])}
    nodes_by_id = _node_map(graph)
    prepared = []
    for item in assessments:
        copied = dict(item)
        evidence_items = [
            evidence_by_id[evidence_id]
            for evidence_id in item.get("evidence_ids", [])
            if evidence_id in evidence_by_id
        ]
        evidence_profile = _classify_profit_evidence(evidence_items)
        source_node = nodes_by_id.get(item.get("target_entity_id"), {})
        copied["source_entity_id"] = item.get("target_entity_id", "")
        copied["source_entity_name"] = source_node.get("name") or item.get("target_entity_id", "")
        copied["assessment_subject"] = copied["source_entity_name"]
        copied["relation_to_subject"] = _profit_relation_to_subject(item)
        copied["profit_evidence"] = evidence_profile
        copied["evidence_count"] = len(evidence_profile["evidence_ids"])
        copied["status"] = _profit_pool_status(item, evidence_profile)
        copied["limitations"] = _profit_pool_limitations(item, evidence_profile)
        if copied["status"] != "已验证" and copied.get("value_level") == "高":
            copied["display_value_level"] = "候选"
        else:
            copied["display_value_level"] = copied.get("value_level") or "待验证"
        copied["summary"] = _profit_pool_display_summary(copied, evidence_profile)
        copied["basis"] = _profit_pool_display_basis(copied, evidence_profile)
        prepared.append(copied)
    return _dedupe_by_id(_prefer_specific_profit_pool_segments(graph, prepared))


def _prefer_specific_profit_pool_segments(
    graph: Dict[str, List[Dict[str, Any]]],
    assessments: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    target_ids = {item.get("target_entity_id") for item in assessments}
    parent_ids_with_children = {
        edge.get("source")
        for edge in graph.get("edges", [])
        if edge.get("relation_type") == "HAS_SUBNODE"
        and edge.get("source") in target_ids
        and edge.get("target") in target_ids
    }
    if not parent_ids_with_children:
        return assessments
    return [
        item for item in assessments
        if item.get("target_entity_id") not in parent_ids_with_children
    ]


def _profit_relation_to_subject(assessment: Dict[str, Any]) -> str:
    scope = assessment.get("scope")
    if scope == "entity":
        return "entity_profit_pool"
    if scope == "segment":
        return "segment_profit_pool"
    return "related_profit_pool"


def _classify_profit_evidence(evidence_items: List[Dict[str, Any]]) -> Dict[str, Any]:
    direct_ids = []
    indirect_ids = []
    weak_ids = []
    for item in evidence_items:
        evidence_id = item.get("id")
        text = " ".join(
            str(value or "")
            for value in [
                item.get("evidence_target"),
                item.get("source_type"),
                item.get("title"),
                item.get("summary"),
                item.get("description"),
            ]
        )
        target = str(item.get("evidence_target") or "").strip()
        has_direct_keyword = _contains_any_text(text, PROFIT_DIRECT_KEYWORDS)
        has_weak_keyword = _contains_any_text(text, PROFIT_WEAK_KEYWORDS)
        if has_direct_keyword or (target in PROFIT_DIRECT_EVIDENCE_TARGETS and not has_weak_keyword):
            direct_ids.append(evidence_id)
        elif _contains_any_text(text, PROFIT_INDIRECT_KEYWORDS):
            indirect_ids.append(evidence_id)
        elif target in PROFIT_WEAK_EVIDENCE_TARGETS or has_weak_keyword:
            weak_ids.append(evidence_id)
        else:
            indirect_ids.append(evidence_id)
    return {
        "direct_economic_evidence_ids": _dedupe_values(direct_ids),
        "indirect_business_evidence_ids": _dedupe_values(indirect_ids),
        "weak_or_non_profit_evidence_ids": _dedupe_values(weak_ids),
        "evidence_ids": _dedupe_values(item.get("id") for item in evidence_items),
    }


def _contains_any_text(text: str, keywords: Set[str]) -> bool:
    return any(keyword and keyword in text for keyword in keywords)


def _profit_pool_status(assessment: Dict[str, Any], evidence_profile: Dict[str, List[str]]) -> str:
    direct_count = len(evidence_profile.get("direct_economic_evidence_ids", []))
    indirect_count = len(evidence_profile.get("indirect_business_evidence_ids", []))
    if direct_count >= 2 and assessment.get("scope") == "entity":
        return "已验证"
    if direct_count >= 2:
        return "初步判断"
    if direct_count == 1 and indirect_count >= 1:
        return "初步判断"
    if direct_count == 1:
        return "候选利润池"
    return "待验证"


def _profit_pool_limitations(
    assessment: Dict[str, Any],
    evidence_profile: Dict[str, List[str]],
) -> str:
    notes = []
    if assessment.get("scope") == "segment":
        source = assessment.get("inherited_from_name") or assessment.get("inherited_from") or "所属产业环节"
        notes.append(f"该利润池判断继承自 {source} 产业环节，不是目标实体自身财务结论。")
    if not evidence_profile.get("direct_economic_evidence_ids"):
        notes.append("当前利润类直接证据不足，不能仅凭技术、部署、融资或集中度证据确定为高利润池。")
    elif len(evidence_profile.get("direct_economic_evidence_ids", [])) < 2:
        notes.append("当前只有有限直接经济证据，仍需补充利润率、现金流或盈利周期数据。")
    return " ".join(notes)


def _profit_pool_display_summary(
    assessment: Dict[str, Any],
    evidence_profile: Dict[str, List[str]],
) -> str:
    subject = assessment.get("source_entity_name") or assessment.get("assessment_subject") or "该环节"
    raw_summary = str(assessment.get("summary") or "").rstrip("。")
    status = assessment.get("status")
    direct_count = len(evidence_profile.get("direct_economic_evidence_ids", []))
    if status in {"已验证", "初步判断"} and direct_count >= 1:
        if subject == "GPU":
            return "GPU环节存在明显利润池，但利润主要集中于头部厂商；行业高利润不代表所有 GPU 企业都容易获利。"
        return f"{raw_summary}；该判断已有一定收入、规模或利润相关证据支撑，但仍需结合利润率和现金流继续验证。"
    return f"{subject}具备形成利润池的潜力，但当前直接财务证据不足，暂按候选或待验证判断。"


def _profit_pool_display_basis(
    assessment: Dict[str, Any],
    evidence_profile: Dict[str, List[str]],
) -> str:
    direct_count = len(evidence_profile.get("direct_economic_evidence_ids", []))
    indirect_count = len(evidence_profile.get("indirect_business_evidence_ids", []))
    weak_count = len(evidence_profile.get("weak_or_non_profit_evidence_ids", []))
    if direct_count:
        return f"利润池依据优先来自 {direct_count} 条收入、利润、市场规模或议价相关证据；另有 {indirect_count} 条间接业务证据。"
    return f"当前引用证据中直接经济证据不足，主要是 {weak_count + indirect_count} 条技术、部署、融资、份额或产业链线索，不能单独证明高利润池。"


def _select_assessments(
    graph: Dict[str, List[Dict[str, Any]]],
    assessment_types: Set[str],
    node_ids: Set[str],
) -> List[Dict[str, Any]]:
    normalized_types = {_normalize_assessment_type(item) for item in assessment_types}
    candidates = [
        item for item in graph.get("assessments", [])
        if _normalize_assessment_type(item.get("type") or item.get("assessment_type", "")) in normalized_types
    ]
    if not node_ids:
        return candidates
    scoped = [item for item in candidates if item.get("target_entity_id") in node_ids]
    return scoped


def _industry_structure_answer(
    graph: Dict[str, List[Dict[str, Any]]],
    question: str,
) -> Dict[str, Any]:
    segments = [
        node for node in graph.get("nodes", [])
        if node.get("type") == "IndustrySegment"
    ]
    layer_order = ["上游基础层", "中游设施层", "下游服务层", "支撑生态层"]
    segments.sort(
        key=lambda node: (
            layer_order.index(node.get("layer")) if node.get("layer") in layer_order else len(layer_order),
            node.get("segment") or "",
            node.get("name") or "",
        )
    )
    segment_ids = {node["id"] for node in segments}
    relations = [
        edge for edge in graph.get("edges", [])
        if edge.get("source") in segment_ids or edge.get("target") in segment_ids
    ][:30]
    assessments = [
        item for item in graph.get("assessments", [])
        if item.get("target_entity_id") in segment_ids
    ]
    evidence = _dedupe_by_id(
        _evidence_for_nodes(graph, segments)
        + _evidence_for_relations(graph, relations)
        + _evidence_for_assessments(graph, assessments)
    )

    return {
        "question": question,
        "answer_type": ANSWER_TYPES["industry_structure"],
        "answer": _build_industry_structure_answer(segments),
        "industry_boundary": _build_industry_boundary(segments),
        "entities": segments,
        "relations": relations,
        "evidence": evidence,
        "assessments": assessments,
        "profit_pool": [],
        "control_points": [],
        "market_opportunity": [],
        "entry_barriers": [],
        "domestic_substitution": [],
        "cooperation_value": [],
        "risks": [],
        "business_value": None,
        "analysis_dimensions": {},
        "limitations": "当前 /api/agent 是规则版 Agent；产业链层级划分基于现有 CSV 图谱中的 layer、segment 和 entity_type 字段。",
    }


def _build_industry_structure_answer(segments: List[Dict[str, Any]]) -> str:
    grouped: Dict[str, List[str]] = {}
    for segment in segments:
        grouped.setdefault(segment.get("layer") or "未标注层级", []).append(
            segment.get("name") or segment.get("segment") or segment.get("id", "")
        )
    layer_order = ["上游基础层", "中游设施层", "下游服务层", "支撑生态层"]
    layer_parts = []
    for layer in layer_order:
        names = grouped.get(layer, [])
        if names:
            layer_parts.append(f"{layer}包括：{'、'.join(names)}")
    return (
        "AI 基建产业链当前按 layer / segment / entity_type 组织，"
        "其中 layer 表示产业层级，segment 表示产业环节，entity_type 表示实体类型。"
        "当前图谱采用四层结构：上游基础层、中游设施层、下游服务层、支撑生态层。"
        + (" " + "；".join(layer_parts) + "。" if layer_parts else "")
    )


def _evidence_for_nodes(
    graph: Dict[str, List[Dict[str, Any]]],
    nodes: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    evidence_by_id = {item["id"]: item for item in graph.get("evidence", [])}
    result = []
    node_ids = {node["id"] for node in nodes}
    for node in nodes:
        for evidence_id in node.get("evidence_ids", []):
            if evidence_id in evidence_by_id:
                result.append(evidence_by_id[evidence_id])
    for item in graph.get("evidence", []):
        if node_ids.intersection(item.get("related_node_ids", [])):
            result.append(item)
    return _dedupe_by_id(result)


def _evidence_for_relations(
    graph: Dict[str, List[Dict[str, Any]]],
    relations: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    evidence_by_id = {item["id"]: item for item in graph.get("evidence", [])}
    result = []
    for relation in relations:
        for evidence_id in relation.get("evidence_ids", []):
            if evidence_id in evidence_by_id:
                result.append(evidence_by_id[evidence_id])
    return _dedupe_by_id(result)


def _evidence_for_assessments(
    graph: Dict[str, List[Dict[str, Any]]],
    assessments: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    evidence_by_id = {item["id"]: item for item in graph.get("evidence", [])}
    result = []
    for assessment in assessments:
        for evidence_id in assessment.get("evidence_ids", []):
            if evidence_id in evidence_by_id:
                result.append(evidence_by_id[evidence_id])
    return _dedupe_by_id(result)


def _build_industry_boundary(nodes: List[Dict[str, Any]]) -> Dict[str, Any]:
    return {
        "industry": "AI基建",
        "layer": _single_or_list(node.get("layer") for node in nodes),
        "segment": _single_or_list(node.get("segment") for node in nodes),
        "entity_type": _single_or_list(node.get("type") for node in nodes),
        "industry_chain": "AI基建产业链",
        "industry_segment": _names_by_type(nodes, {"IndustrySegment"}),
        "technology": _names_by_type(nodes, {"Technology"}),
        "product_service": _names_by_type(nodes, {"ProductService", "Product"}),
        "company": _names_by_type(nodes, {"Company"}),
    }


def _single_or_list(values: Any) -> Any:
    unique = sorted({value for value in values if value})
    if len(unique) == 1:
        return unique[0]
    return unique


def _names_by_type(nodes: List[Dict[str, Any]], types: Set[str]) -> List[str]:
    return [node.get("name", "") for node in nodes if node.get("type") in types and node.get("name")]


def _build_answer(
    answer_type: str,
    nodes: List[Dict[str, Any]],
    relations: List[Dict[str, Any]],
    assessments: List[Dict[str, Any]],
    value_role: List[Dict[str, Any]],
    profit_pool: List[Dict[str, Any]],
    control_points: List[Dict[str, Any]],
    market_opportunity: List[Dict[str, Any]],
    entry_barriers: List[Dict[str, Any]],
    domestic_substitution: List[Dict[str, Any]],
    cooperation_value: List[Dict[str, Any]],
    risks: List[Dict[str, Any]],
    business_value: Optional[Dict[str, Any]],
) -> str:
    if answer_type == ANSWER_TYPES["business_value"]:
        return _build_business_value_answer(
            nodes,
            relations,
            value_role,
            profit_pool,
            control_points,
            market_opportunity,
            entry_barriers,
            risks,
            business_value,
        )

    if answer_type == ANSWER_TYPES["comprehensive"]:
        return _build_comprehensive_answer(
            nodes,
            relations,
            assessments,
            profit_pool,
            control_points,
            market_opportunity,
            entry_barriers,
            domestic_substitution,
            cooperation_value,
            risks,
        )

    node_text = "、".join(
        f"{node.get('name')}（{node.get('layer') or '未标注层级'}，{node.get('segment') or '未标注环节'}）"
        for node in nodes[:5]
    )
    relation_text = "；".join(
        (relation.get("summary") or relation.get("description") or "").rstrip("。")
        for relation in relations[:3]
    )
    assessment_text = _format_assessments(assessments[:3])

    parts = ["基于当前 AI 基建产业链知识图谱，第二周 Agent 接口形成以下结构化回答："]
    if answer_type == ANSWER_TYPES["profit"] and profit_pool:
        parts.append(f"利润池判断：{_format_assessments(profit_pool[:5])}。")
    elif answer_type == ANSWER_TYPES["control"] and control_points:
        parts.append(f"控制点判断：{_format_assessments(control_points[:5])}。")
    elif answer_type == ANSWER_TYPES["risk"] and risks:
        parts.append(f"风险判断：{_format_assessments(risks[:5])}。")
    elif node_text:
        parts.append(f"产业链定位：{node_text}。")

    if relation_text:
        parts.append(f"相关关系：{relation_text}。")
    if assessment_text and answer_type not in {ANSWER_TYPES["profit"], ANSWER_TYPES["control"], ANSWER_TYPES["risk"]}:
        parts.append(f"相关分析判断：{assessment_text}。")
    if len(parts) == 1:
        parts.append("当前图谱中没有找到足够的结构化信息，需要继续补充实体、关系、证据或分析判断。")
    return "\n".join(parts)


def _build_business_value_answer(
    nodes: List[Dict[str, Any]],
    relations: List[Dict[str, Any]],
    value_role: List[Dict[str, Any]],
    profit_pool: List[Dict[str, Any]],
    control_points: List[Dict[str, Any]],
    market_opportunity: List[Dict[str, Any]],
    entry_barriers: List[Dict[str, Any]],
    risks: List[Dict[str, Any]],
    business_value: Optional[Dict[str, Any]],
) -> str:
    primary = nodes[0] if nodes else {}
    primary_name = business_value.get("target_name") if business_value else primary.get("name")
    primary_name = primary_name or "该节点"
    if not business_value:
        return (
            f"当前图谱暂时无法对{primary_name}形成商业价值评分：缺少可用的价值作用、利润池、控制点、市场空间、"
            "进入壁垒、合作价值、国产替代机会或风险 assessment，不能默认给出高价值结论。"
        )
    if business_value.get("scope") == "unknown":
        return (
            "当前问题没有明确商业价值分析对象，系统没有自动使用检索排序第一的节点代替回答。"
            f"{business_value.get('recommendation')}"
        )

    if business_value.get("scope") == "industry":
        segments = "、".join(item.get("name", "") for item in business_value.get("representative_segments", [])[:5])
        source_text = f"该判断来自产业级多环节汇总（代表性环节：{segments or '当前图谱覆盖有限'}），"
    elif business_value.get("scope") == "segment":
        inherited = "、".join(business_value.get("inherited_from", []))
        source_text = f"该判断来自产业环节评估{f'（{inherited}）' if inherited else ''}，"
    else:
        source_text = "该判断包含节点直接评估，"
    strengths = "、".join(business_value.get("strengths", [])[:3]) or "现有优势维度有限"
    risks_text = "、".join(business_value.get("risks", [])[:2]) or "当前未匹配到突出的风险项"
    relation_text = "；".join(
        (relation.get("summary") or relation.get("description") or "").rstrip("。")
        for relation in relations[:2]
        if relation.get("summary") or relation.get("description")
    )
    score_text = (
        f"评分 {business_value.get('score')}"
        if business_value.get("score") is not None
        else "评分待补充"
    )
    parts = [
        f"综合来看，{primary_name}商业价值等级为 {business_value.get('grade')}，{score_text}，置信度为{business_value.get('confidence')}。",
        f"{source_text}主要价值来源包括：{strengths}。",
    ]
    if value_role:
        parts.append(f"价值作用：{_format_assessments(value_role[:1])}。")
    if market_opportunity:
        parts.append(f"市场机会：{_format_assessments(market_opportunity[:2])}。")
    if profit_pool:
        parts.append(f"利润池：{_format_assessments(profit_pool[:2])}。")
    if control_points:
        parts.append(f"控制点：{_format_assessments(control_points[:2])}。")
    if entry_barriers:
        parts.append(f"进入壁垒：{_format_assessments(entry_barriers[:2])}。")
    if relation_text:
        parts.append(f"产业关系：{relation_text}。")
    parts.append(f"主要风险：{risks_text}。建议：{business_value.get('recommendation')}")
    parts.append("信息边界：不编造 ROI、市场份额、利润率或市场规模，所有判断以当前 graph.json 与 assessments 为准。")
    return "\n".join(parts)


def _build_comprehensive_answer(
    nodes: List[Dict[str, Any]],
    relations: List[Dict[str, Any]],
    assessments: List[Dict[str, Any]],
    profit_pool: List[Dict[str, Any]],
    control_points: List[Dict[str, Any]],
    market_opportunity: List[Dict[str, Any]],
    entry_barriers: List[Dict[str, Any]],
    domestic_substitution: List[Dict[str, Any]],
    cooperation_value: List[Dict[str, Any]],
    risks: List[Dict[str, Any]],
) -> str:
    primary = nodes[0] if nodes else {}
    primary_name = primary.get("name") or "该节点"
    position = (
        f"{primary_name}位于{primary.get('layer') or '未标注层级'}"
        f"的{primary.get('segment') or '未标注环节'}，"
        f"功能是{(primary.get('description') or primary.get('summary') or '当前图谱未补充详细功能说明').rstrip('。')}。"
    )
    relation_text = "；".join(
        (relation.get("summary") or relation.get("description") or "").rstrip("。")
        for relation in relations[:3]
        if relation.get("summary") or relation.get("description")
    )
    profit_text = _format_assessments(profit_pool[:3])
    control_text = _format_assessments(control_points[:3])
    market_text = _format_assessments(market_opportunity[:2])
    entry_text = _format_assessments(entry_barriers[:2])
    domestic_text = _format_assessments(domestic_substitution[:1])
    cooperation_text = _format_assessments(cooperation_value[:1])
    risk_text = _format_assessments(risks[:2])

    parts = [f"综合来看，{position}"]
    if relation_text:
        parts.append(f"从上下游关系看，{relation_text}。")
    if control_text:
        parts.append(f"控制点方面，当前 assessments 支持的判断包括：{control_text}。")
    else:
        parts.append("控制点方面，当前图谱未提供足够的控制点评估，不能直接下确定结论。")
    if entry_text:
        parts.append(f"进入壁垒方面，当前 assessments 单独给出的判断包括：{entry_text}。")
    if profit_text:
        parts.append(f"利润池方面，当前 assessments 支持的判断包括：{profit_text}。")
    else:
        parts.append("利润池方面，当前图谱没有足够数据支撑利润规模、毛利率或市场份额判断。")
    if market_text:
        parts.append(f"市场空间方面，当前 assessments 将其作为市场机会判断，而不是严格等同于利润池：{market_text}。")
    if domestic_text:
        parts.append(f"国产替代方面，相关判断包括：{domestic_text}。")
    if cooperation_text:
        parts.append(f"合作价值方面，相关判断包括：{cooperation_text}。")
    if risk_text:
        parts.append(f"风险边界方面，相关判断包括：{risk_text}。")
    if assessments:
        parts.append("上述结论仅基于已匹配的实体、关系、证据和 assessments，不外推未入库的市场数据。")
    return "\n".join(parts)


def _format_assessments(assessments: List[Dict[str, Any]]) -> str:
    parts = []
    for item in assessments:
        level = item.get("display_value_level") or item.get("value_level") or "待确认"
        source = ""
        if item.get("scope") == "segment" and (item.get("inherited_from_name") or item.get("inherited_from")):
            source = f"，继承自{item.get('inherited_from_name') or item.get('inherited_from')}"
        status = f"，{item.get('status')}" if item.get("status") else ""
        parts.append(
            f"{item.get('type', '分析判断')}（{level}{status}{source}）："
            f"{item.get('summary', '').rstrip('。')}"
        )
    return "；".join(parts)


def _build_limitations() -> str:
    if is_llm_configured():
        return "当前 /api/agent 仍使用规则版 Agent 流程，尚未调用已配置的真实 LLM。"
    return "当前 /api/agent 是规则/模拟版 Agent，未接入真实大模型；输出受 graph.json 中结构化数据覆盖范围限制。"


def _build_limitations_for_context(context: Dict[str, Any]) -> str:
    notes = [_build_limitations()]
    if not context.get("evidence"):
        notes.append("当前图谱检索结果中没有直接证据，不能将回答视为完整事实结论。")
    if not context.get("profit_pool"):
        notes.append("当前上下文未匹配到利润池 assessment，不判断利润规模、毛利率或市场份额。")
    if not context.get("control_points"):
        notes.append("当前上下文未匹配到控制点 assessment，不直接判断控制力强弱。")
    return " ".join(notes)


def _build_analysis_dimensions(context: Dict[str, Any]) -> Dict[str, bool]:
    return {
        "positioning": bool(context.get("entities")),
        "upstream_downstream": bool(context.get("relations")),
        "evidence_supported": bool(context.get("evidence")),
        "profit_pool_supported": bool(context.get("profit_pool")),
        "control_point_supported": bool(context.get("control_points")),
        "market_opportunity_supported": bool(context.get("market_opportunity")),
        "entry_barrier_supported": bool(context.get("entry_barriers")),
        "business_value_supported": bool(context.get("business_value")),
    }


def _build_llm_context(
    rule_result: Dict[str, Any],
    operator_context: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    entities = rule_result.get("matched_nodes") or rule_result.get("entities", [])
    relations = rule_result.get("matched_edges") or rule_result.get("relations", [])
    is_comprehensive = rule_result.get("answer_type") in {
        ANSWER_TYPES["comprehensive"],
        ANSWER_TYPES["business_value"],
    }
    assessment_limit = 8 if is_comprehensive else 5
    context = {
        "question": rule_result.get("question", ""),
        "answer_type": rule_result.get("answer_type", ""),
        "industry_boundary": rule_result.get("industry_boundary", {}),
        "nodes": [_summarize_node(item) for item in entities[:5]],
        "edges": [_summarize_edge(item) for item in relations[:8]],
        "evidence": [_summarize_evidence(item) for item in rule_result.get("evidence", [])[:8]],
        "assessments": [_summarize_assessment(item) for item in rule_result.get("assessments", [])[:assessment_limit]],
        "value_role": [_summarize_assessment(item) for item in rule_result.get("value_role", [])[:2]],
        "profit_pool": [_summarize_assessment(item) for item in rule_result.get("profit_pool", [])[:3]],
        "control_points": [_summarize_assessment(item) for item in rule_result.get("control_points", [])[:3]],
        "market_opportunity": [_summarize_assessment(item) for item in rule_result.get("market_opportunity", [])[:3]],
        "entry_barriers": [_summarize_assessment(item) for item in rule_result.get("entry_barriers", [])[:3]],
        "domestic_substitution": [_summarize_assessment(item) for item in rule_result.get("domestic_substitution", [])[:2]],
        "cooperation_value": [_summarize_assessment(item) for item in rule_result.get("cooperation_value", [])[:2]],
        "risks": [_summarize_assessment(item) for item in rule_result.get("risks", [])[:3]],
        "business_value": _summarize_business_value(rule_result.get("business_value")),
        "context_policy": (
            "只基于本上下文回答；不能编造上下文中不存在的实体、关系、证据或分析判断。"
            "value_role 只代表 assessment_type=价值作用；"
            "profit_pool 只代表 assessment_type=利润池；market_opportunity 只代表市场空间，不能直接等同利润池。"
            "control_points 只代表控制点强度；entry_barriers、domestic_substitution、cooperation_value 需单独表述，不能统称控制点。"
            "scope=segment 表示该判断来自产业环节继承，不是节点直接评估。"
            "business_value.score、grade、confidence 由后端计算，模型不得修改或重新计算。"
        ),
        "limitations": rule_result.get("limitations", ""),
    }
    # 图算子补充上下文(关系链路/影响波及链):紧凑摘要,并追加使用约束。
    if operator_context:
        context.update(operator_context)
        policy_extra = ""
        if "relation_paths" in operator_context:
            policy_extra += (
                "relation_paths 是图谱算出的两主体真实关系链路,回答关系问题必须按 chain 描述路径,"
                "不得编造链路之外的中间主体。"
            )
        if "impact_scope" in operator_context:
            policy_extra += (
                "impact_scope 是图谱多跳追溯的真实波及链:回答影响/断供类问题必须按 downstream_levels "
                "逐层说明传导(第1层直接影响,第2层经由第1层传导),并结合 upstream_levels 说明其依赖;"
                "不得引入波及链之外的主体作为波及对象。"
            )
        context["context_policy"] = context["context_policy"] + policy_extra
    return context


def _merge_deepseek_result(
    rule_result: Dict[str, Any],
    llm_result: Dict[str, Any],
) -> Dict[str, Any]:
    limitations = str(llm_result.get("limitations") or "")
    if not rule_result.get("evidence"):
        missing_evidence_note = "当前图谱检索结果中没有直接证据，回答仅基于已有结构化节点、关系或分析判断。"
        limitations = f"{limitations} {missing_evidence_note}".strip()

    result = {
        "question": rule_result.get("question", ""),
        "answer_type": llm_result.get("answer_type") or rule_result.get("answer_type"),
        "answer": llm_result.get("answer") or rule_result.get("answer", ""),
        "industry_boundary": rule_result.get("industry_boundary", {}),
        "entities": rule_result.get("entities", []),
        "relations": rule_result.get("relations", []),
        "evidence": rule_result.get("evidence", []),
        "assessments": rule_result.get("assessments", []),
        "value_role": rule_result.get("value_role", []),
        "profit_pool": rule_result.get("profit_pool", []),
        "control_points": rule_result.get("control_points", []),
        "market_opportunity": rule_result.get("market_opportunity", []),
        "entry_barriers": rule_result.get("entry_barriers", []),
        "domestic_substitution": rule_result.get("domestic_substitution", []),
        "cooperation_value": rule_result.get("cooperation_value", []),
        "risks": rule_result.get("risks", []),
        "business_value": rule_result.get("business_value"),
        "analysis_dimensions": rule_result.get("analysis_dimensions", {}),
        "limitations": limitations,
        "mode": "deepseek",
    }
    result["matched_nodes"] = result["entities"]
    result["matched_edges"] = result["relations"]
    result["keywords"] = []
    return result


def _summarize_node(node: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": node.get("id", ""),
        "name": node.get("name", ""),
        "layer": node.get("layer", ""),
        "entity_type": node.get("entity_type") or node.get("type", ""),
    }


def _summarize_edge(edge: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "source": edge.get("source", ""),
        "target": edge.get("target", ""),
        "relation_type": edge.get("relation_type") or edge.get("type", ""),
    }


def _summarize_evidence(evidence: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": evidence.get("id", ""),
        "title": evidence.get("title", ""),
        "summary": evidence.get("summary", ""),
    }


def _summarize_assessment(assessment: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": assessment.get("id", ""),
        "target_entity_id": assessment.get("target_entity_id", ""),
        "assessment_type": assessment.get("assessment_type") or assessment.get("type", ""),
        "value_level": assessment.get("value_level", ""),
        "score": assessment.get("score", ""),
        "summary": assessment.get("summary", ""),
        "basis": assessment.get("basis", ""),
        "evidence_ids": assessment.get("evidence_ids", []),
        "scope": assessment.get("scope", ""),
        "inherited_from": assessment.get("inherited_from", ""),
        "inherited_from_name": assessment.get("inherited_from_name", ""),
        "source_entity_name": assessment.get("source_entity_name", ""),
        "relation_to_subject": assessment.get("relation_to_subject", ""),
        "status": assessment.get("status", ""),
        "limitations": assessment.get("limitations", ""),
    }


def _summarize_business_value(business_value: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not business_value:
        return None
    return {
        "score": business_value.get("score"),
        "grade": business_value.get("grade"),
        "confidence": business_value.get("confidence"),
        "summary": business_value.get("summary", ""),
        "core_dimensions": business_value.get("core_dimensions", []),
        "auxiliary_dimensions": business_value.get("auxiliary_dimensions", []),
        "strengths": business_value.get("strengths", [])[:5],
        "risks": business_value.get("risks", [])[:4],
        "recommendation": business_value.get("recommendation", ""),
        "scope": business_value.get("scope", ""),
        "inherited_from": business_value.get("inherited_from", []),
        "assessment_count": business_value.get("assessment_count", 0),
        "evidence_count": business_value.get("evidence_count", 0),
        "limitations": business_value.get("limitations", ""),
    }
