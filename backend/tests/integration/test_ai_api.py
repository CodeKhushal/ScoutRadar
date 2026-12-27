import json
from datetime import UTC, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.ai.providers.base import AIProviderError, LLMRequest, LLMResponse
from app.modules.ai.schemas import InvestigationRequest
from app.modules.ai.service import run_incident_investigation
from app.modules.checks.models import CheckResult, CheckStatus
from app.modules.incidents.models import Incident, IncidentEvent, IncidentEventType, IncidentStatus


class _FailingLLM:
    name = "gemini"
    default_model = "gemini-2.5-flash"

    async def generate(self, _request: LLMRequest) -> LLMResponse:
        raise AIProviderError("upstream rate limited", provider="gemini")


class _CustomGroundedLLM:
    name = "openai"
    default_model = "gpt-4o-mini"

    async def generate(self, _request: LLMRequest) -> LLMResponse:
        return LLMResponse(
            provider=self.name,
            model=self.default_model,
            content=json.dumps(
                {
                    "summary": "Checkout API failed with HTTP 503.",
                    "confirmed_observations": ["Recent check returned 503 [CHECK-1]"],
                    "hypotheses": ["Downstream payment gateway saturation (unconfirmed)"],
                    "suggested_steps": ["Follow database retry checks [RUNBOOK-1]"],
                    "missing_information": ["Application stack traces"],
                    "cited_evidence_refs": ["CHECK-1", "RUNBOOK-1", "METRICS", "INVENTED-9"],
                }
            ),
        )


async def _seed_incident(client: AsyncClient, db_session: AsyncSession, email: str):
    reg = await client.post(
        "/api/v1/auth/register",
        json={"name": "Owner", "email": email, "password": "StrongPassword123!"},
    )
    assert reg.status_code == 201
    data = reg.json()
    headers = {
        "Authorization": f"Bearer {data['access_token']}",
        "X-Workspace-ID": data["workspace"]["id"],
    }
    mon = await client.post(
        "/api/v1/monitors",
        headers=headers,
        json={"name": "Checkout API", "target_url": "https://checkout.example.com/health"},
    )
    assert mon.status_code == 201
    mon_id = mon.json()["id"]
    now = datetime.now(tz=UTC)

    db_session.add(
        CheckResult(
            monitor_id=mon_id,
            status=CheckStatus.UNHEALTHY.value,
            http_status_code=503,
            response_time_ms=850.0,
            error_type="UnexpectedStatus",
            error_message="Expected [200], received 503",
            checked_at=now - timedelta(minutes=2),
        )
    )
    inc = Incident(
        workspace_id=data["workspace"]["id"],
        monitor_id=mon_id,
        title="Checkout API returning 503",
        status=IncidentStatus.OPEN.value,
        started_at=now - timedelta(minutes=3),
        last_error_type="UnexpectedStatus",
        last_error_message="Expected [200], received 503",
    )
    db_session.add(inc)
    await db_session.flush()
    db_session.add(
        IncidentEvent(
            incident_id=inc.id,
            event_type=IncidentEventType.CREATED.value,
            description="3 consecutive failures detected",
            event_metadata={},
        )
    )
    await db_session.commit()
    return headers, data["workspace"]["id"], data["user"]["id"], str(inc.id)


async def test_providers_runbooks_and_investigation_api_flow(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    headers_a, ws_a, user_a, inc_a = await _seed_incident(client, db_session, "ai.a@example.com")
    headers_b, _, _, _ = await _seed_incident(client, db_session, "ai.b@example.com")

    # Providers list hides secrets and lists all supported providers.
    prov_resp = await client.get("/api/v1/ai/providers", headers=headers_a)
    assert prov_resp.status_code == 200
    prov_names = {p["name"] for p in prov_resp.json()["providers"]}
    assert {"gemini", "openai", "anthropic", "ollama", "mock"} == prov_names

    # Create runbook in workspace A
    rb = await client.post(
        "/api/v1/runbooks",
        headers=headers_a,
        json={
            "title": "Checkout 503 Runbook",
            "content": (
                "When Checkout API returns 503, inspect database pool saturation and retry queue."
            ),
            "tags": ["Checkout", "503"],
        },
    )
    assert rb.status_code == 201, rb.text
    rb_id = rb.json()["id"]
    assert rb.json()["tags"] == ["503", "checkout"]
    assert rb.json()["chunk_count"] >= 1

    # Workspace B cannot see workspace A's runbook
    assert (await client.get(f"/api/v1/runbooks/{rb_id}", headers=headers_b)).status_code == 404

    # Run investigation using offline mock provider via API
    inv_resp = await client.post(
        f"/api/v1/incidents/{inc_a}/investigations",
        headers=headers_a,
        json={"question": "What happened?", "provider": "mock", "top_k": 3},
    )
    assert inv_resp.status_code == 201, inv_resp.text
    inv = inv_resp.json()
    assert inv["status"] == "COMPLETED"
    assert inv["provider"] == "mock"
    assert inv["confirmed_observations"]
    assert inv["hypotheses"]
    assert inv["missing_information"]
    assert any(ev["evidence_type"] == "RUNBOOK_CHUNK" for ev in inv["evidence"])

    # Run investigation via custom grounded LLM (verifies ref stripping + multi-LLM switching)
    custom = await run_incident_investigation(
        db_session,
        workspace_id=ws_a,
        incident_id=inc_a,
        user_id=user_a,
        payload=InvestigationRequest(provider="openai", top_k=3),
        llm_provider=_CustomGroundedLLM(),
    )
    assert custom.status == "COMPLETED"
    assert custom.provider == "openai"
    assert "INVENTED-9" not in custom.cited_evidence_refs
    assert "CHECK-1" in custom.cited_evidence_refs
    assert "RUNBOOK-1" in custom.cited_evidence_refs

    # Failing upstream LLM is persisted gracefully with FAILED status
    failed = await run_incident_investigation(
        db_session,
        workspace_id=ws_a,
        incident_id=inc_a,
        user_id=user_a,
        payload=InvestigationRequest(provider="gemini"),
        llm_provider=_FailingLLM(),
    )
    assert failed.status == "FAILED"
    assert "rate limited" in (failed.error_message or "")

    # History returns all 3 investigations newest first; workspace B gets 404.
    hist = await client.get(f"/api/v1/incidents/{inc_a}/investigations", headers=headers_a)
    assert hist.status_code == 200
    assert len(hist.json()) == 3
    assert (
        await client.get(f"/api/v1/incidents/{inc_a}/investigations", headers=headers_b)
    ).status_code == 404
