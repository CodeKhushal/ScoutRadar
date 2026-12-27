import json
import re
from dataclasses import dataclass

SYSTEM_PROMPT = """You are ScoutRadar's Incident Investigation Assistant.
Analyze ONLY the supplied monitoring evidence, incident timeline, metrics, and runbook excerpts.

STRICT RULES:
1. NEVER invent a root cause or claim certainty without direct evidence.
2. Clearly separate CONFIRMED OBSERVATIONS (stated in evidence) from HYPOTHESES (unconfirmed).
3. Reference ONLY supplied evidence IDs: [CHECK-1], [EVENT-1], [RUNBOOK-1], or [METRICS].
4. Explicitly state missing information (e.g., application logs, traces, deploy history).
5. Suggest safe, read-only diagnostic steps. NEVER instruct destructive production actions.

Respond ONLY with valid JSON matching this exact schema:
{
  "summary": "Brief factual summary of the incident.",
  "confirmed_observations": ["..."],
  "hypotheses": ["..."],
  "suggested_steps": ["..."],
  "missing_information": ["..."],
  "cited_evidence_refs": ["CHECK-1", "METRICS"]
}"""

_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL)


@dataclass(frozen=True)
class ParsedInvestigation:
    summary: str
    confirmed_observations: list[str]
    hypotheses: list[str]
    suggested_steps: list[str]
    missing_information: list[str]
    cited_evidence_refs: list[str]


def _as_str_list(value: object) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item).strip() for item in value if str(item).strip()]


def parse_investigation_response(
    raw_content: str,
    *,
    valid_refs: frozenset[str],
) -> ParsedInvestigation:
    """Parse structured JSON from any LLM provider and strip ungrounded evidence refs."""
    cleaned = raw_content.strip()
    fence_match = _FENCE_RE.search(cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        return ParsedInvestigation(
            summary=raw_content.strip()[:1000] or "AI returned an unstructured response.",
            confirmed_observations=[],
            hypotheses=[],
            suggested_steps=[],
            missing_information=["Model output was not valid JSON; review raw_response."],
            cited_evidence_refs=[],
        )

    if not isinstance(data, dict):
        return ParsedInvestigation(
            summary="AI returned an unexpected non-object response.",
            confirmed_observations=[],
            hypotheses=[],
            suggested_steps=[],
            missing_information=["Model output did not match the expected JSON object schema."],
            cited_evidence_refs=[],
        )

    raw_refs = _as_str_list(data.get("cited_evidence_refs"))
    verified_refs: list[str] = []
    seen: set[str] = set()
    for ref in raw_refs:
        normalized = ref.strip("[] ").upper()
        if normalized in valid_refs and normalized not in seen:
            seen.add(normalized)
            verified_refs.append(normalized)

    return ParsedInvestigation(
        summary=str(data.get("summary", "")).strip(),
        confirmed_observations=_as_str_list(data.get("confirmed_observations")),
        hypotheses=_as_str_list(data.get("hypotheses")),
        suggested_steps=_as_str_list(data.get("suggested_steps")),
        missing_information=_as_str_list(data.get("missing_information")),
        cited_evidence_refs=verified_refs,
    )
