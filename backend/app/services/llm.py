"""LLM access, isolated behind a tiny protocol so agents are testable and the provider is swappable."""

from typing import Protocol, TypeVar

from pydantic import BaseModel

from app.core.config import Settings

T = TypeVar("T", bound=BaseModel)


class LLMClient(Protocol):
    model_name: str

    async def generate(self, schema: type[T], system: str, prompt: str) -> T:
        """Return an instance of `schema` produced by the model (structured output)."""
        ...


class GeminiClient:
    """Google Gemini through the official LangChain integration (langchain-google-genai)."""

    def __init__(self, settings: Settings) -> None:
        # Imported lazily: keeps app startup light and lets tests run without touching the SDK.
        from langchain_google_genai import ChatGoogleGenerativeAI

        assert settings.gemini_api_key is not None
        self.model_name = settings.gemini_model
        self._chat = ChatGoogleGenerativeAI(
            model=settings.gemini_model,
            api_key=settings.gemini_api_key.get_secret_value(),
            # No temperature: current Gemini models ignore it. Output variance is handled by the auditor.
            timeout=settings.llm_timeout_seconds,
            max_retries=2,  # absorbs transient 503 "high demand" responses
        )

    async def generate(self, schema: type[T], system: str, prompt: str) -> T:
        structured = self._chat.with_structured_output(schema)
        result = await structured.ainvoke([("system", system), ("human", prompt)])
        if isinstance(result, schema):
            return result
        return schema.model_validate(result)


def build_llm_client(settings: Settings) -> LLMClient | None:
    """None when GEMINI_API_KEY is not configured (the app then reports it honestly)."""
    if settings.gemini_api_key is None:
        return None
    return GeminiClient(settings)
