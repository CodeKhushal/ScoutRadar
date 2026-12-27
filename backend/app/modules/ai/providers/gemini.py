import httpx

from app.modules.ai.providers.base import AIProviderError, LLMRequest, LLMResponse

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"


class GeminiProvider:
    name = "gemini"

    def __init__(
        self,
        *,
        api_key: str,
        default_model: str = "gemini-3.5-flash-lite",
        embedding_model: str = "text-embedding-004",
        timeout_seconds: int = 30,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.api_key = api_key
        self.default_model = default_model
        self.model = embedding_model
        self.timeout_seconds = timeout_seconds
        self.transport = transport

    def _require_key(self) -> None:
        if not self.api_key:
            raise AIProviderError(
                "GEMINI_API_KEY is not configured",
                provider=self.name,
                status_code=503,
            )

    async def generate(self, request: LLMRequest) -> LLMResponse:
        self._require_key()
        model = request.model or self.default_model
        url = f"{GEMINI_BASE_URL}/models/{model}:generateContent"
        payload = {
            "system_instruction": {"parts": [{"text": request.system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": request.user_prompt}]}],
            "generationConfig": {
                "temperature": request.temperature,
                "maxOutputTokens": request.max_tokens,
                "responseMimeType": "application/json",
            },
        }
        try:
            async with httpx.AsyncClient(
                timeout=self.timeout_seconds, transport=self.transport
            ) as client:
                resp = await client.post(url, params={"key": self.api_key}, json=payload)
        except httpx.RequestError as exc:
            raise AIProviderError(f"Gemini request failed: {exc}", provider=self.name) from exc

        if resp.status_code >= 400:
            raise AIProviderError(
                f"Gemini API error ({resp.status_code}): {resp.text[:240]}",
                provider=self.name,
            )

        data = resp.json()
        try:
            text = data["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError, TypeError) as exc:
            raise AIProviderError(
                "Gemini returned an unexpected response payload",
                provider=self.name,
            ) from exc

        return LLMResponse(provider=self.name, model=model, content=text)

    async def embed(self, texts: list[str]) -> list[list[float]]:
        self._require_key()
        if not texts:
            return []
        url = f"{GEMINI_BASE_URL}/models/{self.model}:batchEmbedContents"
        payload = {
            "requests": [
                {
                    "model": f"models/{self.model}",
                    "content": {"parts": [{"text": text}]},
                }
                for text in texts
            ]
        }
        try:
            async with httpx.AsyncClient(
                timeout=self.timeout_seconds, transport=self.transport
            ) as client:
                resp = await client.post(url, params={"key": self.api_key}, json=payload)
        except httpx.RequestError as exc:
            raise AIProviderError(f"Gemini embedding failed: {exc}", provider=self.name) from exc

        if resp.status_code >= 400:
            raise AIProviderError(
                f"Gemini embedding error ({resp.status_code}): {resp.text[:240]}",
                provider=self.name,
            )

        data = resp.json()
        try:
            return [item["values"] for item in data["embeddings"]]
        except (KeyError, TypeError) as exc:
            raise AIProviderError(
                "Gemini returned an unexpected embedding payload",
                provider=self.name,
            ) from exc
