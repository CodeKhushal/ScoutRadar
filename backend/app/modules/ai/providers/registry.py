from app.core.config import Settings, get_settings
from app.core.exceptions import BadRequestError
from app.modules.ai.providers.anthropic import AnthropicProvider
from app.modules.ai.providers.base import EmbeddingProvider, LLMProvider, LLMProviderInfo
from app.modules.ai.providers.gemini import GeminiProvider
from app.modules.ai.providers.mock import LocalHashEmbeddingProvider, MockLLMProvider
from app.modules.ai.providers.ollama import OllamaProvider
from app.modules.ai.providers.openai_compat import OpenAICompatibleProvider

SUPPORTED_LLM_PROVIDERS = ("gemini", "openai", "anthropic", "ollama", "mock")


def list_llm_providers(settings: Settings | None = None) -> list[LLMProviderInfo]:
    cfg = settings or get_settings()
    default_name = cfg.ai_default_provider.lower()
    return [
        LLMProviderInfo(
            name="gemini",
            label="Google Gemini",
            default_model=cfg.gemini_model,
            configured=bool(cfg.gemini_api_key),
            supports_embeddings=True,
            is_default=default_name == "gemini",
        ),
        LLMProviderInfo(
            name="openai",
            label="OpenAI / Compatible",
            default_model=cfg.openai_model,
            configured=bool(cfg.openai_api_key),
            supports_embeddings=True,
            is_default=default_name == "openai",
        ),
        LLMProviderInfo(
            name="anthropic",
            label="Anthropic Claude",
            default_model=cfg.anthropic_model,
            configured=bool(cfg.anthropic_api_key),
            supports_embeddings=False,
            is_default=default_name == "anthropic",
        ),
        LLMProviderInfo(
            name="ollama",
            label="Ollama (Local)",
            default_model=cfg.ollama_model,
            configured=bool(cfg.ollama_base_url),
            supports_embeddings=True,
            is_default=default_name == "ollama",
        ),
        LLMProviderInfo(
            name="mock",
            label="Mock (Offline Demo)",
            default_model=MockLLMProvider.default_model,
            configured=True,
            supports_embeddings=False,
            is_default=default_name == "mock",
        ),
    ]


def get_llm_provider(
    provider_name: str | None = None,
    *,
    settings: Settings | None = None,
) -> LLMProvider:
    cfg = settings or get_settings()
    name = (provider_name or cfg.ai_default_provider).strip().lower()

    if name == "gemini":
        return GeminiProvider(
            api_key=cfg.gemini_api_key,
            default_model=cfg.gemini_model,
            embedding_model=cfg.gemini_embedding_model,
            timeout_seconds=cfg.ai_request_timeout_seconds,
        )
    if name == "openai":
        return OpenAICompatibleProvider(
            api_key=cfg.openai_api_key,
            base_url=cfg.openai_base_url,
            default_model=cfg.openai_model,
            embedding_model=cfg.openai_embedding_model,
            timeout_seconds=cfg.ai_request_timeout_seconds,
        )
    if name == "anthropic":
        return AnthropicProvider(
            api_key=cfg.anthropic_api_key,
            default_model=cfg.anthropic_model,
            timeout_seconds=cfg.ai_request_timeout_seconds,
        )
    if name == "ollama":
        return OllamaProvider(
            base_url=cfg.ollama_base_url,
            default_model=cfg.ollama_model,
            embedding_model=cfg.ollama_embedding_model,
            timeout_seconds=cfg.ai_request_timeout_seconds,
        )
    if name == "mock":
        return MockLLMProvider()

    allowed = ", ".join(SUPPORTED_LLM_PROVIDERS)
    raise BadRequestError(
        f"Unsupported LLM provider '{name}'. Choose one of: {allowed}",
        code="UNSUPPORTED_AI_PROVIDER",
    )


def get_embedding_provider(
    provider_name: str | None = None,
    *,
    settings: Settings | None = None,
) -> EmbeddingProvider:
    cfg = settings or get_settings()
    name = (provider_name or cfg.ai_embedding_provider).strip().lower()

    if name == "gemini" and cfg.gemini_api_key:
        return GeminiProvider(
            api_key=cfg.gemini_api_key,
            default_model=cfg.gemini_model,
            embedding_model=cfg.ai_embedding_model or cfg.gemini_embedding_model,
            timeout_seconds=cfg.ai_request_timeout_seconds,
        )
    if name == "openai" and cfg.openai_api_key:
        return OpenAICompatibleProvider(
            api_key=cfg.openai_api_key,
            base_url=cfg.openai_base_url,
            default_model=cfg.openai_model,
            embedding_model=cfg.ai_embedding_model or cfg.openai_embedding_model,
            timeout_seconds=cfg.ai_request_timeout_seconds,
        )
    if name == "ollama" and cfg.ollama_base_url:
        return OllamaProvider(
            base_url=cfg.ollama_base_url,
            default_model=cfg.ollama_model,
            embedding_model=cfg.ai_embedding_model or cfg.ollama_embedding_model,
            timeout_seconds=cfg.ai_request_timeout_seconds,
        )
    return LocalHashEmbeddingProvider()
