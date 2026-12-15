from openai import OpenAI
from app.config import settings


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