"""Model factory — returns a LangChain chat model based on config.

Imports provider packages lazily so only the selected provider needs
to be installed.
"""

from __future__ import annotations

from langchain_core.language_models import BaseChatModel

from config import settings


def get_model() -> BaseChatModel:
    """Build and return the chat model for the configured provider."""
    provider = settings.llm_provider.lower()
    model = settings.llm_model

    if provider == "groq":
        settings.require_groq_key()
        from langchain_groq import ChatGroq
        return ChatGroq(model=model, temperature=0)

    if provider == "ollama":
        try:
            from langchain_ollama import ChatOllama
        except ImportError:
            raise RuntimeError(
                "langchain-ollama is not installed. Run: uv add langchain-ollama"
            )
        return ChatOllama(model=model, base_url=settings.ollama_base_url, temperature=0)

    if provider == "anthropic":
        if not settings.anthropic_api_key:
            raise RuntimeError(
                "ANTHROPIC_API_KEY is not set. Add it to your .env file."
            )
        try:
            from langchain_anthropic import ChatAnthropic
        except ImportError:
            raise RuntimeError(
                "langchain-anthropic is not installed. Run: uv add langchain-anthropic"
            )
        return ChatAnthropic(model=model, temperature=0)

    if provider == "openai":
        if not settings.openai_api_key:
            raise RuntimeError(
                "OPENAI_API_KEY is not set. Add it to your .env file."
            )
        try:
            from langchain_openai import ChatOpenAI
        except ImportError:
            raise RuntimeError(
                "langchain-openai is not installed. Run: uv add langchain-openai"
            )
        return ChatOpenAI(model=model, temperature=0)

    raise RuntimeError(
        f"Unknown LLM_PROVIDER '{provider}'. "
        "Supported: groq, ollama, anthropic, openai"
    )
