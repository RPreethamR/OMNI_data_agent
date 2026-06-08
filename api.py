"""Optional FastAPI endpoint for the standalone agent.

Run: uv run uvicorn api:app --reload
"""

from __future__ import annotations

from fastapi import FastAPI
from pydantic import BaseModel

from agent import build_agent, run_turn

app = FastAPI(title="omni data-agent")
_agent = None


def _get_agent():
    global _agent
    if _agent is None:
        _agent = build_agent()
    return _agent


class ChatRequest(BaseModel):
    message: str
    thread_id: str = "default"


class ChatResponse(BaseModel):
    answer: str
    thread_id: str


@app.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest) -> ChatResponse:
    agent = _get_agent()
    answer = run_turn(agent, req.message, req.thread_id)
    return ChatResponse(answer=answer, thread_id=req.thread_id)
