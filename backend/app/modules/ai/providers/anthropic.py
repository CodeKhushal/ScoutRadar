import httpx

from app.modules.ai.providers.base import AIProviderError, LLMRequest, LLMResponse

ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"


class AnthropicProvider:
    name = "anthropic"

    def __init__(
        self,
        *,
        api_key: str,
        default_model: str = "claude-3-5-sonnet-latest",
        timeout_seconds: int = 30,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.api_key = api_key
        self.default_model = default_model
        self.timeout_seconds = timeout_seconds
        self.transport = transport

    async def generate(self, request: LLMRequest) -> LLMResponse:
        if not self.api_key:
            raise AIProviderError(
                "ANTHROPIC_API_KEY is not configured",
                provider=self.name,
                status_code=503,
            )

        model = request.model or self.default_model
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        }
        payload = {
            "model": model,
            "max_tokens": request.max_tokens,
            "temperature": request.temperature,
            "system": request.system_prompt,
            "messages": [{"role": "user", "content": request.user_prompt}],
        }
        try:
            async with httpx.AsyncClient(
                timeout=self.timeout_seconds, transport=self.transport
            ) as client:
                resp = await client.post(ANTHROPIC_URL, headers=headers, json=payload)
        except httpx.RequestError as exc:
            raise AIProviderError(f"Anthropic request failed: {exc}", provider=self.name) from exc

        if resp.status_code >= 400:
            raise AIProviderError(
                f"Anthropic API error ({resp.status_code}): {resp.text[:240]}",
                provider=self.name,
            )

        data = resp.json()
        try:
            text_blocks = [
                block["text"] for block in data["content"] if block.get("type") == "text"
            ]
            content = "\n".join(text_blocks)
        except (KeyError, TypeError) as exc:
            raise AIProviderError(
                "Anthropic returned an unexpected response payload",
                provider=self.name,
            ) from exc

        return LLMResponse(provider=self.name, model=model, content=content)
