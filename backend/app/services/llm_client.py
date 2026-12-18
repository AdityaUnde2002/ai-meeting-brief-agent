from openai import OpenAI
from app.config import settings
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_ollama import ChatOllama
from langchain_openai import ChatOpenAI


def get_llm_client() -> tuple[OpenAI, str]:
    """Return (OpenAI-compatible client, model_name) based on LLM_PROVIDER."""
    provider = settings.llm_provider

    if provider == "ollama":
        client = OpenAI(base_url=settings.ollama_base_url, api_key="ollama")
        return client, settings.ollama_model

    if provider == "gemini":
        if not settings.google_api_key:
            raise ValueError("GOOGLE_API_KEY is missing in .env")
        client = OpenAI(
            base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
            api_key=settings.google_api_key,
        )
        return client, settings.gemini_model

    if provider == "openrouter":
        if not settings.openrouter_api_key:
            raise ValueError("OPENROUTER_API_KEY is missing in .env")
        client = OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=settings.openrouter_api_key,
        )
        return client, settings.openrouter_model

    raise ValueError(f"Unsupported LLM_PROVIDER: {provider}")


def quick_chat(prompt: str, system: str = "You are a concise assistant.") -> str:
    client, model = get_llm_client()
    resp = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
        temperature=0.2,
    )
    return resp.choices[0].message.content or ""

def get_chat_model(temperature: float = 0.1) -> BaseChatModel:
    """Return a LangChain ChatModel (Ollama / Gemini / OpenRouter) based on LLM_PROVIDER."""
    provider = settings.llm_provider

    if provider == "ollama":
        # Note: ChatOllama expects http://localhost:11434 (without /v1)
        ollama_host = settings.ollama_base_url.removesuffix("/v1").rstrip("/")
        return ChatOllama(
            model=settings.ollama_model,
            base_url=ollama_host,
            temperature=temperature,
        )

    if provider == "gemini":
        if not settings.google_api_key:
            raise ValueError("GOOGLE_API_KEY is missing in .env")
        return ChatOpenAI(
            model=settings.gemini_model,
            api_key=settings.google_api_key,
            base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
            temperature=temperature,
        )

    if provider == "openrouter":
        if not settings.openrouter_api_key:
            raise ValueError("OPENROUTER_API_KEY is missing in .env")
        return ChatOpenAI(
            model=settings.openrouter_model,
            api_key=settings.openrouter_api_key,
            base_url="https://openrouter.ai/api/v1",
            temperature=temperature,
        )

    raise ValueError(f"Unsupported LLM_PROVIDER: {provider}")   