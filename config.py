"""Typed settings loaded from environment / .env file."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


def _env(key: str, default: str | None = None) -> str | None:
    return os.environ.get(key, default)


@dataclass(frozen=True)
class Settings:
    """Application settings — validated lazily so MCP can start without a Groq key."""

    llm_provider: str = field(default_factory=lambda: _env("LLM_PROVIDER", "groq"))
    llm_model: str = field(default_factory=lambda: _env("LLM_MODEL", "openai/gpt-oss-120b"))
    groq_api_key: str | None = field(default_factory=lambda: _env("GROQ_API_KEY"))
    duckdb_path: str = field(default_factory=lambda: _env("DUCKDB_PATH", "./data.duckdb"))
    max_rows: int = field(default_factory=lambda: int(_env("MAX_ROWS", "100")))
    agent_recursion_limit: int = field(default_factory=lambda: int(_env("AGENT_RECURSION_LIMIT", "25")))
    ollama_base_url: str = field(default_factory=lambda: _env("OLLAMA_BASE_URL", "http://localhost:11434"))
    anthropic_api_key: str | None = field(default_factory=lambda: _env("ANTHROPIC_API_KEY"))
    openai_api_key: str | None = field(default_factory=lambda: _env("OPENAI_API_KEY"))

    def require_groq_key(self) -> str:
        """Return the Groq key or raise with an actionable message."""
        if not self.groq_api_key:
            raise RuntimeError(
                "GROQ_API_KEY is not set. Get a free key at https://console.groq.com "
                "and add it to your .env file."
            )
        return self.groq_api_key


settings = Settings()
