import json

import httpx
import pytest

from app.core.config import Settings
from app.core.exceptions import BadRequestError
from app.modules.ai.chunking import chunk_text, cosine_similarity
from app.modules.ai.prompts import parse_investigation_response
from app.modules.ai.providers.anthropic import AnthropicProvider
from app.modules.ai.providers.base import AIProviderError, LLMRequest
from app.modules.ai.providers.gemini import GeminiProvider
from app.modules.ai.providers.mock import LocalHashEmbeddingProvider, MockLLMProvider
from app.modules.ai.providers.ollama import OllamaProvider
from app.modules.ai.providers.openai_compat import OpenAICompatibleProvider
from app.modules.ai.providers.registry import get_llm_provider, list_llm_providers


def test_chunk_text_and_cosine_similarity() -> None:
    text = ("Paragraph one about timeouts and retries.\n\n" * 10).strip()
    chunks = chunk_text(text, chunk_size=120, overlap=20)
    assert len(chunks) >= 2
    assert all(len(c) <= 120 for c in chunks)

    assert cosine_similarity([1.0, 0.0], [1.0, 0.0]) == pytest.approx(1.0)
    assert cosine_similarity([1.0, 0.0], [0.0, 1.0]) == pytest.approx(0.0)
    assert cosine_similarity([1.0], [1.0, 2.0]) == 0.0


def test_parse_investigation_strips_invented_evidence_refs() -> None:
    raw = """```json
    {
      "summary": "API returned 500 errors.",
      "confirmed_observations": ["Three 500 checks [CHECK-1]"],
      "hypotheses": ["Database pool exhaustion (unconfirmed)"],
      "suggested_steps": ["Check DB pool metrics"],
      "missing_information": ["Server logs"],
      "cited_evidence_refs": ["CHECK-1", "RUNBOOK-99", "[metrics]", "FAKE-1"]
    }
    ```"""
    parsed = parse_investigation_response(raw, valid_refs=frozenset({"CHECK-1", "METRICS"}))
    assert parsed.summary == "API returned 500 errors."
    assert parsed.cited_evidence_refs == ["CHECK-1", "METRICS"]


def test_parse_investigation_handles_non_json() -> None:
    parsed = parse_investigation_response("plain text failure", valid_refs=frozenset())
    assert parsed.summary == "plain text failure"
    assert parsed.cited_evidence_refs == []
    assert parsed.missing_information


def test_provider_registry_lists_and_rejects_unknown() -> None:
    settings = Settings(gemini_api_key="g-test", openai_api_key="", ai_default_provider="gemini")
    infos = {info.name: info for info in list_llm_providers(settings)}
    assert infos["gemini"].configured is True
    assert infos["gemini"].is_default is True
    assert infos["openai"].configured is False
    assert infos["mock"].configured is True

    assert isinstance(get_llm_provider("gemini", settings=settings), GeminiProvider)
    assert isinstance(get_llm_provider("mock", settings=settings), MockLLMProvider)
    with pytest.raises(BadRequestError):
        get_llm_provider("unknown-llm", settings=settings)


async def test_gemini_provider_generate_and_embed() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if "generateContent" in str(request.url):
            return httpx.Response(
                200,
                json={"candidates": [{"content": {"parts": [{"text": '{"summary":"ok"}'}]}}]},
            )
        return httpx.Response(200, json={"embeddings": [{"values": [0.1, 0.2]}]})

    provider = GeminiProvider(api_key="k", transport=httpx.MockTransport(handler))
    res = await provider.generate(LLMRequest(system_prompt="sys", user_prompt="usr"))
    assert res.provider == "gemini"
    assert json.loads(res.content)["summary"] == "ok"

    vecs = await provider.embed(["hello"])
    assert vecs == [[0.1, 0.2]]


async def test_openai_anthropic_and_ollama_providers() -> None:
    req = LLMRequest(system_prompt="sys", user_prompt="usr")

    openai = OpenAICompatibleProvider(
        api_key="sk-test",
        transport=httpx.MockTransport(
            lambda r: httpx.Response(
                200,
                json=(
                    {"choices": [{"message": {"content": '{"summary":"oa"}'}}]}
                    if "chat/completions" in str(r.url)
                    else {"data": [{"index": 0, "embedding": [0.5, 0.5]}]}
                ),
            )
        ),
    )
    assert (await openai.generate(req)).provider == "openai"
    assert await openai.embed(["hi"]) == [[0.5, 0.5]]

    anthropic = AnthropicProvider(
        api_key="ant-test",
        transport=httpx.MockTransport(
            lambda _r: httpx.Response(
                200, json={"content": [{"type": "text", "text": '{"summary":"cl"}'}]}
            )
        ),
    )
    assert (await anthropic.generate(req)).provider == "anthropic"

    ollama = OllamaProvider(
        transport=httpx.MockTransport(
            lambda r: httpx.Response(
                200,
                json=(
                    {"message": {"content": '{"summary":"ol"}'}}
                    if "/api/chat" in str(r.url)
                    else {"embedding": [0.2, 0.3]}
                ),
            )
        )
    )
    assert (await ollama.generate(req)).provider == "ollama"
    assert await ollama.embed(["hi"]) == [[0.2, 0.3]]

    # Missing key raises clean AIProviderError.
    no_key = GeminiProvider(api_key="")
    with pytest.raises(AIProviderError, match="GEMINI_API_KEY"):
        await no_key.generate(req)

    # Local hash embedding is normalized & deterministic.
    local = LocalHashEmbeddingProvider()
    v1 = (await local.embed(["payment timeout 503"]))[0]
    v2 = (await local.embed(["payment timeout 503"]))[0]
    assert v1 == v2
    assert len(v1) == 128
