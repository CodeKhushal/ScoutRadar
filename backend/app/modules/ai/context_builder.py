from dataclasses import dataclass

from app.modules.ai.models import EvidenceType
from app.modules.ai.retriever import RetrievedChunk
from app.modules.analytics.schemas import MonitorMetricsRead
from app.modules.checks.models import CheckResult
from app.modules.incidents.models import Incident
from app.modules.monitors.models import Monitor


@dataclass(frozen=True)
class EvidenceItem:
    ref_id: str
    evidence_type: EvidenceType
    source_id: str | None
    title: str
    excerpt: str
    relevance_score: float | None = None


@dataclass(frozen=True)
class IncidentEvidenceBundle:
    context_text: str
    evidence_items: list[EvidenceItem]
    valid_refs: frozenset[str]


def build_incident_evidence_bundle(
    *,
    incident: Incident,
    monitor: Monitor,
    recent_checks: list[CheckResult],
    metrics: MonitorMetricsRead,
    runbook_chunks: list[RetrievedChunk],
    question: str | None = None,
) -> IncidentEvidenceBundle:
    evidence: list[EvidenceItem] = []
    lines: list[str] = [
        f"INCIDENT: {incident.title}",
        f"- Status: {incident.status} | Severity: {incident.severity}",
        f"- Started at (UTC): {incident.started_at.isoformat()}",
        (
            f"- Resolved at (UTC): "
            f"{incident.resolved_at.isoformat() if incident.resolved_at else 'Active'}"
        ),
        (
            f"- Latest error: {incident.last_error_type or 'None'} — "
            f"{incident.last_error_message or 'N/A'}"
        ),
        "",
        f"MONITOR: {monitor.name}",
        f"- URL: {monitor.target_url} (method={monitor.http_method})",
        f"- Interval: {monitor.check_interval_seconds}s | Timeout: {monitor.timeout_seconds}s",
        f"- Expected status codes: {monitor.expected_status_codes}",
        f"- Thresholds: failure={monitor.failure_threshold}, recovery={monitor.recovery_threshold}",
        "",
    ]

    metrics_excerpt = (
        f"Last 24h: total={metrics.total_checks}, healthy={metrics.healthy_checks}, "
        f"failed={metrics.failed_checks}, uptime={metrics.uptime_percentage}%, "
        f"error_rate={metrics.error_rate_percentage}%, "
        f"avg_ms={metrics.avg_response_time_ms}, p95_ms={metrics.p95_response_time_ms}, "
        f"breakdown={metrics.status_breakdown}"
    )
    evidence.append(
        EvidenceItem(
            ref_id="METRICS",
            evidence_type=EvidenceType.METRIC_SUMMARY,
            source_id=str(monitor.id),
            title="24h Monitor Metrics Summary",
            excerpt=metrics_excerpt,
        )
    )
    lines.append(f"[METRICS] {metrics_excerpt}")
    lines.append("")

    if incident.events:
        lines.append("INCIDENT TIMELINE EVENTS:")
        for idx, ev in enumerate(incident.events, start=1):
            ref = f"EVENT-{idx}"
            excerpt = f"{ev.event_type} at {ev.created_at.isoformat()}: {ev.description}"
            evidence.append(
                EvidenceItem(
                    ref_id=ref,
                    evidence_type=EvidenceType.INCIDENT_EVENT,
                    source_id=str(ev.id),
                    title=f"Event: {ev.event_type}",
                    excerpt=excerpt,
                )
            )
            lines.append(f"[{ref}] {excerpt}")
        lines.append("")

    if recent_checks:
        lines.append("RECENT CHECK RESULTS (newest first):")
        for idx, chk in enumerate(recent_checks[:15], start=1):
            ref = f"CHECK-{idx}"
            excerpt = (
                f"{chk.checked_at.isoformat()} | status={chk.status} | "
                f"http={chk.http_status_code} | latency_ms={chk.response_time_ms} | "
                f"error={chk.error_type or 'None'} ({chk.error_message or 'OK'})"
            )
            evidence.append(
                EvidenceItem(
                    ref_id=ref,
                    evidence_type=EvidenceType.CHECK_RESULT,
                    source_id=str(chk.id),
                    title=f"Check {chk.status} (HTTP {chk.http_status_code or '—'})",
                    excerpt=excerpt,
                )
            )
            lines.append(f"[{ref}] {excerpt}")
        lines.append("")

    if runbook_chunks:
        lines.append("RETRIEVED RUNBOOK EXCERPTS:")
        for idx, chunk in enumerate(runbook_chunks, start=1):
            ref = f"RUNBOOK-{idx}"
            snippet = chunk.content[:600]
            evidence.append(
                EvidenceItem(
                    ref_id=ref,
                    evidence_type=EvidenceType.RUNBOOK_CHUNK,
                    source_id=str(chunk.chunk_id),
                    title=f"Runbook: {chunk.runbook_title}",
                    excerpt=snippet,
                    relevance_score=chunk.score,
                )
            )
            lines.append(
                f"[{ref}] (Runbook: {chunk.runbook_title}, score={chunk.score})\n{snippet}"
            )
        lines.append("")

    if question:
        lines.append(f"USER QUESTION: {question.strip()}")

    return IncidentEvidenceBundle(
        context_text="\n".join(lines),
        evidence_items=evidence,
        valid_refs=frozenset(item.ref_id for item in evidence),
    )
