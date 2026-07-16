from typing import Any, Dict, Literal, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from backend.services.graph_loader import get_node_detail, load_graph
from backend.services.agent_service import deepseek_agent_answer, rule_agent_answer
from backend.services.decision_service import DecisionRequestData, analyze_market_entry
from backend.services.graph_analysis import get_analyzer
from backend.services.llm_client import LLMJSONParseError
from backend.services.qa_service import answer_question
from backend.services.search_service import search_graph


app = FastAPI(title="AI Infra Knowledge Agent Demo API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


class AskRequest(BaseModel):
    question: str
    mode: str = "rules"


class DecisionAnalysisRequest(BaseModel):
    question: str
    scenario: str = "market_entry"
    retrieval_mode: Literal["graph_only", "graph_web"] = "graph_only"
    constraints: Optional[Dict[str, Any]] = None


@app.get("/api/health")
def health() -> Dict[str, Any]:
    graph = load_graph()
    return {
        "status": "ok",
        "node_count": len(graph["nodes"]),
        "edge_count": len(graph["edges"]),
        "evidence_count": len(graph["evidence"]),
        "assessment_count": len(graph.get("assessments", [])),
    }


@app.get("/api/graph")
def graph() -> Dict[str, Any]:
    return load_graph()


@app.get("/api/node/{node_id}")
def node_detail(node_id: str) -> Dict[str, Any]:
    detail = get_node_detail(node_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Node not found")
    return detail


@app.get("/api/search")
def search(q: str = Query(..., min_length=1)) -> Dict[str, Any]:
    return search_graph(load_graph(), q)


@app.get("/api/analysis/path")
def analysis_path(
    source: str = Query(..., min_length=1),
    target: str = Query(..., min_length=1),
    k: int = Query(3, ge=1, le=5),
) -> Dict[str, Any]:
    """NetworkX 链路查询:两主体之间的关系路径(最短 + 备选),支持名称或 ID。"""
    result = get_analyzer().find_paths(source, target, k=k)
    if not result.get("ok"):
        raise HTTPException(status_code=404, detail=result.get("error", "查询失败"))
    return result


@app.get("/api/analysis/reach")
def analysis_reach(
    node: str = Query(..., min_length=1),
    direction: str = Query("downstream", pattern="^(upstream|downstream)$"),
    depth: int = Query(3, ge=1, le=5),
) -> Dict[str, Any]:
    """沿业务流(供给/生产/服务/支撑)做上下游多跳追溯(问答联动图谱用)。"""
    result = get_analyzer().trace(node, direction=direction, depth=depth)
    if not result.get("ok"):
        raise HTTPException(status_code=404, detail=result.get("error", "查询失败"))
    return result


@app.post("/api/ask")
def ask(request: AskRequest) -> Dict[str, Any]:
    if not request.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty")
    graph_data = load_graph()
    mode = request.mode.strip().lower()
    if mode in {"", "rules", "rule"}:
        return answer_question(graph_data, request.question)
    if mode == "deepseek":
        try:
            return deepseek_agent_answer(graph_data, request.question)
        except Exception as exc:
            fallback = answer_question(graph_data, request.question)
            fallback["mode"] = "rules_fallback"
            if isinstance(exc, LLMJSONParseError):
                parse_reason = (
                    "DeepSeek 输出被 max_tokens 截断"
                    if exc.finish_reason == "length"
                    else "DeepSeek 返回内容不是合法 JSON"
                )
                failure_reason = (
                    f"{parse_reason}，已回退到规则版回答。"
                    f"finish_reason={exc.finish_reason or 'unknown'} "
                    f"raw_content_length={exc.raw_content_length} "
                    f"raw_content_preview={exc.raw_content_preview_500} "
                    f"raw_content_tail={exc.raw_content_tail_500}"
                )
            else:
                failure_reason = f"DeepSeek 调用失败，已回退到规则版回答。失败原因：{exc}"
            fallback["limitations"] = (
                f"{fallback.get('limitations', '')} {failure_reason}"
            ).strip()
            return fallback
    raise HTTPException(status_code=400, detail="mode must be 'rules' or 'deepseek'")


@app.post("/api/decision-analysis")
def decision_analysis(request: DecisionAnalysisRequest) -> Dict[str, Any]:
    if not request.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty")
    if request.scenario != "market_entry":
        raise HTTPException(status_code=400, detail="scenario must be 'market_entry'")
    try:
        return analyze_market_entry(
            load_graph(),
            DecisionRequestData(
                question=request.question,
                scenario=request.scenario,
                retrieval_mode=request.retrieval_mode,
                constraints=request.constraints,
            ),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/agent")
def agent(request: AskRequest) -> Dict[str, Any]:
    if not request.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty")
    graph_data = load_graph()
    mode = request.mode.strip().lower()
    if mode in {"", "rules", "rule"}:
        result = rule_agent_answer(graph_data, request.question)
        result["mode"] = "rules"
        return result
    if mode == "deepseek":
        try:
            return deepseek_agent_answer(graph_data, request.question)
        except Exception as exc:
            fallback = rule_agent_answer(graph_data, request.question)
            fallback["mode"] = "rules_fallback"
            if isinstance(exc, LLMJSONParseError):
                parse_reason = (
                    "DeepSeek 输出被 max_tokens 截断"
                    if exc.finish_reason == "length"
                    else "DeepSeek 返回内容不是合法 JSON"
                )
                failure_reason = (
                    f"{parse_reason}，已回退到规则版 Agent。"
                    f"finish_reason={exc.finish_reason or 'unknown'} "
                    f"raw_content_length={exc.raw_content_length} "
                    f"raw_content_preview={exc.raw_content_preview_500} "
                    f"raw_content_tail={exc.raw_content_tail_500}"
                )
            else:
                failure_reason = f"DeepSeek 调用失败，已回退到规则版 Agent。失败原因：{exc}"
            fallback["limitations"] = (
                f"{fallback.get('limitations', '')} {failure_reason}"
            ).strip()
            return fallback
    raise HTTPException(status_code=400, detail="mode must be 'rules' or 'deepseek'")
