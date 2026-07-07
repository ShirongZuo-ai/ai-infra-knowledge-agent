from typing import Any, Dict

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from backend.services.graph_loader import get_node_detail, load_graph
from backend.services.agent_service import rule_agent_answer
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


@app.post("/api/ask")
def ask(request: AskRequest) -> Dict[str, Any]:
    if not request.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty")
    return answer_question(load_graph(), request.question)


@app.post("/api/agent")
def agent(request: AskRequest) -> Dict[str, Any]:
    if not request.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty")
    return rule_agent_answer(load_graph(), request.question)
