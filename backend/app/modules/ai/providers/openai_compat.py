import httpx

from app.modules.ai.providers.base import AIProviderError, LLMRequest, LLMResponse


class OpenAICompatibleProvider:
    """Supports OpenAI and any OpenAI-compatible API (Groq, DeepSeek, Together, vLLM)."""

    name = "openai"

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str = "https://api.openai.com/v1",
        default_model: str = "gpt-4o-mini",
        embedding_model: str = "text-embedding-3-small",
        timeout_seconds: int = 30,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.default_model = default_model
        self.model = embedding_model
        self.timeout_seconds = timeout_seconds
        self.transport = transport

    def _require_key(self) -> None:
        if not self.api_key:
            raise AIProviderError(
                "OPENAI_API_KEY is not configured",
                provider=self.name,
                status_code=503,
            )

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    async def generate(self, request: LLMRequest) -> LLMResponse:
        self._require_key()
        model = request.model or self.default_model
        payload = {
            "model": model,
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": request.system_prompt},
                {"role": "user", "content": request.user_prompt},
            ],
        }
        try:
            async with httpx.AsyncClient(
                timeout=self.timeout_seconds, transport=self.transport
            ) as client:
                resp = await client.post(
                    f"{self.base_url}/chat/completions",
                    headers=self._headers(),
                    json=payload,
                )
        except httpx.RequestError as exc:
            raise AIProviderError(f"OpenAI request failed: {exc}", provider=self.name) from exc

        if resp.status_code >= 400:
            raise AIProviderError(
                f"OpenAI API error ({resp.status_code}): {resp.text[:240]}",
                provider=self.name,
            )

        data = resp.json()
        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise AIProviderError(
                "OpenAI returned an unexpected response payload",
                provider=self.name,
            ) from exc

        return LLMResponse(provider=self.name, model=model, content=content)

    async def embed(self, texts: list[str]) -> list[list[float]]:
        self._require_key()
        if not texts:
            return []
        try:
            async with httpx.AsyncClient(
                timeout=self.timeout_seconds, transport=self.transport
            ) as client:
                resp = await client.post(
                    f"{self.base_url}/embeddings",
                    headers=self._headers(),
                    json={"model": self.model, "input": texts},
                )
        except httpx.RequestError as exc:
            raise AIProviderError(f"OpenAI embedding failed: {exc}", provider=self.name) from exc

        if resp.status_code >= 400:
            raise AIProviderError(
                f"OpenAI embedding error ({resp.status_code}): {resp.text[:240]}",
                provider=self.name,
            )

        data = resp.json()
        try:
            items = sorted(data["data"], key=lambda item: item["index"])
            return [item["embedding"] for item in items]
        except (KeyError, TypeError) as exc:
            raise AIProviderError(
                "OpenAI returned an unexpected embedding payload",
                provider=self.name,
            ) from exc
