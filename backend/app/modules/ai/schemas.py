from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ProviderInfoRead(BaseModel):
    name: str
    label: str
    default_model: str
    configured: bool
    supports_embeddings: bool
    is_default: bool


class ProvidersResponse(BaseModel):
    default_provider: str
    embedding_provider: str
    providers: list[ProviderInfoRead]


class RunbookCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1, max_length=50000)
    tags: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("title")
    @classmethod
    def strip_title(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Runbook title cannot be blank")
        return cleaned

    @field_validator("tags")
    @classmethod
    def normalize_tags(cls, value: list[str]) -> list[str]:
        return sorted({t.strip().lower() for t in value if t.strip()})


class RunbookUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    content: str | None = Field(default=None, min_length=1, max_length=50000)
    tags: list[str] | None = Field(default=None, max_length=20)

    @field_validator("title")
    @classmethod
    def strip_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Runbook title cannot be blank")
        return cleaned

    @field_validator("tags")
    @classmethod
    def normalize_tags(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        return sorted({t.strip().lower() for t in value if t.strip()})


class RunbookRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    title: str
    content: str
    tags: list[str]
    chunk_count: int = 0
    created_by: UUID | None
    created_at: datetime
    updated_at: datetime


class InvestigationRequest(BaseModel):
    question: str | None = Field(default=None, max_length=1000)
    provider: str | None = Field(default=None, max_length=40)
    model: str | None = Field(default=None, max_length=120)
    top_k: int = Field(default=4, ge=0, le=10)


class InvestigationEvidenceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    ref_id: str
    evidence_type: str
    source_id: str | None
    title: str
    excerpt: str
    relevance_score: float | None


class InvestigationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    incident_id: UUID
    provider: str
    model: str
    prompt_question: str | None
    status: str
    summary: str
    confirmed_observations: list[str]
    hypotheses: list[str]
    suggested_steps: list[str]
    missing_information: list[str]
    cited_evidence_refs: list[str]
    error_message: str | None
    created_by: UUID | None
    created_at: datetime
    evidence: list[InvestigationEvidenceRead]
