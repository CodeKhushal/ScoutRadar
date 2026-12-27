import hashlib
import json
import math
import re

from app.modules.ai.providers.base import LLMRequest, LLMResponse

LOCAL_EMBEDDING_DIM = 128
_TOKEN_RE = re.compile(r"[a-z0-9_]+")
_REF_RE = re.compile(r"\[(CHECK-\d+|EVENT-\d+|RUNBOOK-\d+|METRICS)\]")


def local_hash_embed(text: str, dim: int = LOCAL_EMBEDDING_DIM) -> list[float]:
    """Deterministic lightweight bag-of-tokens hash vector (no external API needed)."""
    vec = [0.0] * dim
    tokens = _TOKEN_RE.findall(text.lower())
    if not tokens:
        return vec
    for token in tokens:
        digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
        idx = int.from_bytes(digest[:4], "little") % dim
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        vec[idx] += sign
    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0:
        vec = [round(v / norm, 6) for v in vec]
    return vec


class LocalHashEmbeddingProvider:
    name = "local"
    model = f"hash-v1-{LOCAL_EMBEDDING_DIM}d"

    async def embed(self, texts: list[str]) -> list[list[float]]:
        return [local_hash_embed(text) for text in texts]


class MockLLMProvider:
    """Deterministic offline provider for local development and tests (never invents causes)."""

    name = "mock"
    default_model = "scoutradar-mock-v1"

    async def generate(self, request: LLMRequest) -> LLMResponse:
        refs = list(dict.fromkeys(_REF_RE.findall(request.user_prompt)))
        check_refs = [r for r in refs if r.startswith("CHECK-")]
        runbook_refs = [r for r in refs if r.startswith("RUNBOOK-")]
        event_refs = [r for r in refs if r.startswith("EVENT-")]

        observations = [
            "Incident evidence was gathered from ScoutRadar telemetry and timeline events."
        ]
        if check_refs:
            observations.append(
                f"Recent check results are available for review ({', '.join(check_refs[:3])})."
            )
        if event_refs:
            observations.append(
                f"Chronological incident lifecycle events recorded ({', '.join(event_refs[:3])})."
            )
        if "METRICS" in refs:
            observations.append(
                "Historical latency and error-rate metrics were included [METRICS]."
            )

        hypotheses = [
            "Upstream service degradation or dependency error may be contributing "
            "(unconfirmed without application logs)."
        ]
        steps = [
            "Inspect server-side application logs around the incident start timestamp.",
            "Verify recent deployments, configuration changes, and upstream dependency health.",
        ]
        if runbook_refs:
            steps.append(
                f"Review matched runbook guidance ({', '.join(runbook_refs[:2])}) "
                "for service-specific recovery steps."
            )

        payload = {
            "summary": (
                "Offline mock analysis summarizing available monitoring evidence. "
                "Configure GEMINI_API_KEY, OPENAI_API_KEY, ANTHROPIC_API_KEY, or Ollama "
                "for live LLM reasoning."
            ),
            "confirmed_observations": observations,
            "hypotheses": hypotheses,
            "suggested_steps": steps,
            "missing_information": [
                "Application runtime logs and distributed traces are not yet ingested.",
                "Live LLM provider API key is not active for this mock response.",
            ],
            "cited_evidence_refs": refs[:8],
        }
        return LLMResponse(
            provider=self.name,
            model=request.model or self.default_model,
            content=json.dumps(payload),
        )
