from dataclasses import dataclass
from typing import Protocol


class AIProviderError(RuntimeError):
    """Raised when an LLM or embedding provider is unavailable or misconfigured."""

    def __init__(self, message: str, *, provider: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.provider = provider
        self.status_code = status_code


@dataclass(frozen=True)
class LLMRequest:
    system_prompt: str
    user_prompt: str
    model: str | None = None
    temperature: float = 0.1
    max_tokens: int = 1200


@dataclass(frozen=True)
class LLMResponse:
    provider: str
    model: str
    content: str


@dataclass(frozen=True)
class LLMProviderInfo:
    name: str
    label: str
    default_model: str
    configured: bool
    supports_embeddings: bool
    is_default: bool


class LLMProvider(Protocol):
    name: str
    default_model: str

    async def generate(self, request: LLMRequest) -> LLMResponse: ...


class EmbeddingProvider(Protocol):
    name: str
    model: str

    async def embed(self, texts: list[str]) -> list[list[float]]: ...
