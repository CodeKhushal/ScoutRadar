import httpx

from app.modules.ai.providers.base import AIProviderError, LLMRequest, LLMResponse


class OllamaProvider:
    """Local Ollama provider for self-hosted/offline LLMs and embeddings."""

    name = "ollama"

    def __init__(
        self,
        *,
        base_url: str = "http://localhost:11434",
        default_model: str = "llama3.1",
        embedding_model: str = "nomic-embed-text",
        timeout_seconds: int = 30,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.default_model = default_model
        self.model = embedding_model
        self.timeout_seconds = timeout_seconds
        self.transport = transport

    async def generate(self, request: LLMRequest) -> LLMResponse:
        model = request.model or self.default_model
        payload = {
            "model": model,
            "stream": False,
            "format": "json",
            "options": {"temperature": request.temperature},
            "messages": [
                {"role": "system", "content": request.system_prompt},
                {"role": "user", "content": request.user_prompt},
            ],
        }
        try:
            async with httpx.AsyncClient(
                timeout=self.timeout_seconds, transport=self.transport
            ) as client:
                resp = await client.post(f"{self.base_url}/api/chat", json=payload)
        except httpx.RequestError as exc:
            raise AIProviderError(f"Ollama request failed: {exc}", provider=self.name) from exc

        if resp.status_code >= 400:
            raise AIProviderError(
                f"Ollama API error ({resp.status_code}): {resp.text[:240]}",
                provider=self.name,
            )

        data = resp.json()
        try:
            content = data["message"]["content"]
        except (KeyError, TypeError) as exc:
            raise AIProviderError(
                "Ollama returned an unexpected response payload",
                provider=self.name,
            ) from exc

        return LLMResponse(provider=self.name, model=model, content=content)

    async def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        vectors: list[list[float]] = []
        try:
            async with httpx.AsyncClient(
                timeout=self.timeout_seconds, transport=self.transport
            ) as client:
                for text in texts:
                    resp = await client.post(
                        f"{self.base_url}/api/embeddings",
                        json={"model": self.model, "prompt": text},
                    )
                    if resp.status_code >= 400:
                        raise AIProviderError(
                            f"Ollama embedding error ({resp.status_code}): {resp.text[:240]}",
                            provider=self.name,
                        )
                    vectors.append(resp.json()["embedding"])
        except (httpx.RequestError, KeyError, TypeError) as exc:
            if isinstance(exc, AIProviderError):
                raise
            raise AIProviderError(f"Ollama embedding failed: {exc}", provider=self.name) from exc
        return vectors
