"""LangGraph agent — standalone reasoning path (Groq / Ollama / etc.)."""

from __future__ import annotations

import time
from typing import Any

from langchain.agents import create_agent
from langgraph.checkpoint.memory import InMemorySaver

from config import settings
from llm import get_model
from tools import ALL_TOOLS

SYSTEM_PROMPT = (
    "You are a careful data analyst. "
    "ALWAYS call `list_tables`, then `describe_table` on the relevant tables, "
    "before writing any SQL. Never invent table or column names — only use ones "
    "you've seen. Use the DuckDB SQL dialect. Prefer a single query with JOINs. "
    "When a query errors, read the error and retry with a fix. "
    "The database is read-only; if asked to modify data, explain you can only read. "
    "When you have results, give a short plain-English answer and include the "
    "relevant table."
)


def build_agent() -> Any:
    """Create the LangGraph agent with tools, memory, and system prompt."""
    model = get_model()
    checkpointer = InMemorySaver()
    agent = create_agent(
        model=model,
        tools=ALL_TOOLS,
        system_prompt=SYSTEM_PROMPT,
        checkpointer=checkpointer,
    )
    return agent


def run_turn(agent: Any, user_text: str, thread_id: str = "default") -> str:
    """Run one user turn and return the final text response.

    Handles Groq 429 rate-limit errors with exponential backoff (up to 2 retries).
    """
    config = {
        "configurable": {"thread_id": thread_id},
        "recursion_limit": settings.agent_recursion_limit,
    }

    last_error = None
    for attempt in range(3):
        try:
            result = agent.invoke(
                {"messages": [{"role": "user", "content": user_text}]},
                config=config,
            )
            # Extract the final AI message
            messages = result.get("messages", [])
            for msg in reversed(messages):
                if hasattr(msg, "content") and msg.content and msg.type == "ai":
                    return msg.content
            return "No response generated."
        except Exception as e:
            error_str = str(e)
            if "429" in error_str or "rate_limit" in error_str.lower():
                last_error = e
                wait = 2 ** attempt
                print(f"  Rate limit hit, waiting {wait}s before retry...")
                time.sleep(wait)
                continue
            raise

    return (
        f"Groq rate limit exceeded after retries. {last_error}\n"
        "Try waiting a minute, or switch to a lighter model:\n"
        "  LLM_MODEL=openai/gpt-oss-20b in your .env"
    )


def stream_turn(agent: Any, user_text: str, thread_id: str = "default"):
    """Stream agent events for one turn, yielding dicts with event info.

    Yields dicts like:
      {"type": "tool_call", "name": "...", "args": "..."}
      {"type": "tool_result", "name": "...", "content": "..."}
      {"type": "token", "content": "..."}
      {"type": "final", "content": "..."}
    """
    config = {
        "configurable": {"thread_id": thread_id},
        "recursion_limit": settings.agent_recursion_limit,
    }

    last_error = None
    for attempt in range(3):
        try:
            final_content = ""
            for event in agent.stream(
                {"messages": [{"role": "user", "content": user_text}]},
                config=config,
                stream_mode="updates",
            ):
                for node_name, node_data in event.items():
                    messages = node_data.get("messages", [])
                    for msg in messages:
                        if msg.type == "ai":
                            # Tool calls
                            if hasattr(msg, "tool_calls") and msg.tool_calls:
                                for tc in msg.tool_calls:
                                    yield {
                                        "type": "tool_call",
                                        "name": tc["name"],
                                        "args": str(tc["args"]),
                                    }
                            # Final text
                            if msg.content and not (hasattr(msg, "tool_calls") and msg.tool_calls):
                                final_content = msg.content
                                yield {"type": "token", "content": msg.content}
                        elif msg.type == "tool":
                            yield {
                                "type": "tool_result",
                                "name": msg.name,
                                "content": msg.content[:200] + ("..." if len(msg.content) > 200 else ""),
                            }

            yield {"type": "final", "content": final_content}
            return

        except Exception as e:
            error_str = str(e)
            if "429" in error_str or "rate_limit" in error_str.lower():
                last_error = e
                wait = 2 ** attempt
                yield {"type": "token", "content": f"\n  Rate limit hit, waiting {wait}s...\n"}
                time.sleep(wait)
                continue
            raise

    yield {
        "type": "final",
        "content": (
            f"Groq rate limit exceeded after retries. {last_error}\n"
            "Try waiting a minute, or switch to a lighter model:\n"
            "  LLM_MODEL=openai/gpt-oss-20b in your .env"
        ),
    }
