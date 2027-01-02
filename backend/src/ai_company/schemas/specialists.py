from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ai_company.schemas.knowledge_citations import ModelKnowledgeCitation
from ai_company.schemas.manager import ModelCallRead
from ai_company.schemas.tasks import TaskRead

EvidenceStatus = Literal["task_input", "assumption"]
QualityVerdict = Literal["pass", "needs_revision", "rejected"]


def _nonempty_items(items: list[str], field_name: str) -> list[str]:
    cleaned = [item.strip() for item in items]
    if any(not item for item in cleaned):
        raise ValueError(f"{field_name} cannot contain blank items")
    return cleaned


class SpecialistStrict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class SpecialistResultStrict(SpecialistStrict):
    knowledge_citations: list[ModelKnowledgeCitation] = Field(
        default_factory=list,
        exclude=True,
        max_length=4,
    )


class ResearchSegment(SpecialistStrict):
    name: str = Field(min_length=1, max_length=120)
    key_pain_points: list[str] = Field(min_length=1, max_length=5)
    rationale: str = Field(min_length=1, max_length=500)

    @field_validator("key_pain_points")
    @classmethod
    def pain_points_nonempty(cls, value: list[str]) -> list[str]:
        return _nonempty_items(value, "key_pain_points")


class ResearchFinding(SpecialistStrict):
    claim: str = Field(min_length=1, max_length=500)
    evidence_status: EvidenceStatus
    validation_method: str = Field(min_length=1, max_length=300)


class MarketResearchResult(SpecialistResultStrict):
    summary: str = Field(min_length=1, max_length=1500)
    research_scope: str = Field(min_length=1, max_length=1000)
    target_segments: list[ResearchSegment] = Field(min_length=1, max_length=5)
    research_questions: list[str] = Field(min_length=3, max_length=10)
    comparison_dimensions: list[str] = Field(min_length=3, max_length=10)
    suggested_methods: list[str] = Field(min_length=1, max_length=6)
    findings: list[ResearchFinding] = Field(min_length=1, max_length=8)
    assumptions: list[str] = Field(min_length=1, max_length=8)
    limitations: list[str] = Field(min_length=1, max_length=8)
    next_steps: list[str] = Field(min_length=1, max_length=8)

    @field_validator(
        "research_questions",
        "comparison_dimensions",
        "suggested_methods",
        "assumptions",
        "limitations",
        "next_steps",
    )
    @classmethod
    def text_lists_nonempty(cls, value: list[str], info: Any) -> list[str]:
        return _nonempty_items(value, str(info.field_name))


class ContentPillar(SpecialistStrict):
    name: str = Field(min_length=1, max_length=120)
    objective: str = Field(min_length=1, max_length=500)
    example_topics: list[str] = Field(min_length=1, max_length=5)

    @field_validator("example_topics")
    @classmethod
    def topics_nonempty(cls, value: list[str]) -> list[str]:
        return _nonempty_items(value, "example_topics")


class ChannelHypothesis(SpecialistStrict):
    channel: str = Field(min_length=1, max_length=120)
    hypothesis: str = Field(min_length=1, max_length=500)


class ContentSequenceItem(SpecialistStrict):
    order: int = Field(ge=1, le=20)
    title: str = Field(min_length=1, max_length=160)
    format: str = Field(min_length=1, max_length=100)
    key_message: str = Field(min_length=1, max_length=500)


class ContentPlanResult(SpecialistResultStrict):
    summary: str = Field(min_length=1, max_length=1500)
    audience: str = Field(min_length=1, max_length=1000)
    core_message: str = Field(min_length=1, max_length=1000)
    content_pillars: list[ContentPillar] = Field(min_length=1, max_length=5)
    channel_hypotheses: list[ChannelHypothesis] = Field(min_length=1, max_length=5)
    content_sequence: list[ContentSequenceItem] = Field(min_length=1, max_length=8)
    call_to_action: str = Field(min_length=1, max_length=500)
    success_metrics: list[str] = Field(min_length=1, max_length=8)
    assumptions: list[str] = Field(min_length=1, max_length=8)
    limitations: list[str] = Field(min_length=1, max_length=8)

    @field_validator("success_metrics", "assumptions", "limitations")
    @classmethod
    def text_lists_nonempty(cls, value: list[str], info: Any) -> list[str]:
        return _nonempty_items(value, str(info.field_name))


class CopyVariant(SpecialistStrict):
    headline: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=2000)


class CopywritingResult(SpecialistResultStrict):
    summary: str = Field(min_length=1, max_length=1200)
    angle: str = Field(min_length=1, max_length=500)
    audience: str = Field(min_length=1, max_length=500)
    headline: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=3000)
    call_to_action: str = Field(min_length=1, max_length=300)
    tone: str = Field(min_length=1, max_length=200)
    variants: list[CopyVariant] = Field(min_length=1, max_length=3)
    claims_to_verify: list[str] = Field(default_factory=list, max_length=10)
    compliance_notes: list[str] = Field(min_length=1, max_length=8)

    @field_validator("claims_to_verify", "compliance_notes")
    @classmethod
    def text_lists_nonempty(cls, value: list[str], info: Any) -> list[str]:
        return _nonempty_items(value, str(info.field_name))


class ImagePrompt(SpecialistStrict):
    purpose: str = Field(min_length=1, max_length=200)
    prompt: str = Field(min_length=1, max_length=1500)
    negative_prompt: str = Field(min_length=1, max_length=800)
    aspect_ratio: str = Field(min_length=1, max_length=20)


class StoryboardScene(SpecialistStrict):
    scene_number: int = Field(ge=1, le=20)
    shot: str = Field(min_length=1, max_length=120)
    visual: str = Field(min_length=1, max_length=500)
    narration: str = Field(min_length=1, max_length=500)
    duration_seconds: int = Field(ge=1, le=120)


class ImageVideoResult(SpecialistResultStrict):
    summary: str = Field(min_length=1, max_length=1500)
    concept: str = Field(min_length=1, max_length=1000)
    visual_style: str = Field(min_length=1, max_length=800)
    image_prompts: list[ImagePrompt] = Field(min_length=1, max_length=5)
    storyboard: list[StoryboardScene] = Field(min_length=1, max_length=8)
    video_script: str = Field(min_length=1, max_length=3000)
    music_mood: str = Field(min_length=1, max_length=300)
    production_notes: list[str] = Field(min_length=1, max_length=8)
    assumptions: list[str] = Field(min_length=1, max_length=8)
    limitations: list[str] = Field(min_length=1, max_length=8)

    @field_validator("production_notes", "assumptions", "limitations")
    @classmethod
    def text_lists_nonempty(cls, value: list[str], info: Any) -> list[str]:
        return _nonempty_items(value, str(info.field_name))


class SolutionComponent(SpecialistStrict):
    name: str = Field(min_length=1, max_length=120)
    purpose: str = Field(min_length=1, max_length=500)
    inputs: list[str] = Field(min_length=1, max_length=5)
    outputs: list[str] = Field(min_length=1, max_length=5)
    dependencies: list[str] = Field(default_factory=list, max_length=5)

    @field_validator("inputs", "outputs")
    @classmethod
    def text_lists_nonempty(cls, value: list[str], info: Any) -> list[str]:
        return _nonempty_items(value, str(info.field_name))


class TechnologyRequirement(SpecialistStrict):
    item: str = Field(min_length=1, max_length=160)
    purpose: str = Field(min_length=1, max_length=500)
    options: list[str] = Field(min_length=1, max_length=5)
    needs_human_approval: bool = True

    @field_validator("options")
    @classmethod
    def options_nonempty(cls, value: list[str]) -> list[str]:
        return _nonempty_items(value, "options")


class ImplementationStep(SpecialistStrict):
    order: int = Field(ge=1, le=20)
    action: str = Field(min_length=1, max_length=800)
    deliverable: str = Field(min_length=1, max_length=300)
    acceptance_criteria: list[str] = Field(min_length=1, max_length=5)

    @field_validator("acceptance_criteria")
    @classmethod
    def criteria_nonempty(cls, value: list[str]) -> list[str]:
        return _nonempty_items(value, "acceptance_criteria")


class RiskItem(SpecialistStrict):
    risk: str = Field(min_length=1, max_length=500)
    mitigation: str = Field(min_length=1, max_length=500)


class TechnologyPlanResult(SpecialistResultStrict):
    summary: str = Field(min_length=1, max_length=1500)
    technical_goal: str = Field(min_length=1, max_length=1000)
    constraints: list[str] = Field(min_length=1, max_length=8)
    assumptions: list[str] = Field(min_length=1, max_length=8)
    solution_components: list[SolutionComponent] = Field(min_length=1, max_length=6)
    data_and_tool_plan: list[TechnologyRequirement] = Field(min_length=1, max_length=6)
    implementation_steps: list[ImplementationStep] = Field(min_length=1, max_length=8)
    risks: list[RiskItem] = Field(min_length=1, max_length=6)
    security_compliance_notes: list[str] = Field(min_length=1, max_length=8)
    out_of_scope: list[str] = Field(min_length=1, max_length=8)
    limitations: list[str] = Field(min_length=1, max_length=8)
    next_steps: list[str] = Field(min_length=1, max_length=8)

    @field_validator(
        "constraints",
        "assumptions",
        "security_compliance_notes",
        "out_of_scope",
        "limitations",
        "next_steps",
    )
    @classmethod
    def text_lists_nonempty(cls, value: list[str], info: Any) -> list[str]:
        return _nonempty_items(value, str(info.field_name))


class AutomationTrigger(SpecialistStrict):
    trigger_type: str = Field(min_length=1, max_length=80)
    description: str = Field(min_length=1, max_length=500)
    preconditions: list[str] = Field(min_length=1, max_length=5)

    @field_validator("preconditions")
    @classmethod
    def preconditions_nonempty(cls, value: list[str]) -> list[str]:
        return _nonempty_items(value, "preconditions")


class AutomationStep(SpecialistStrict):
    order: int = Field(ge=1, le=20)
    name: str = Field(min_length=1, max_length=120)
    system: str = Field(min_length=1, max_length=120)
    action: str = Field(min_length=1, max_length=800)
    inputs: list[str] = Field(min_length=1, max_length=5)
    outputs: list[str] = Field(min_length=1, max_length=5)
    idempotency_key: str = Field(min_length=1, max_length=240)
    on_failure: str = Field(min_length=1, max_length=500)

    @field_validator("inputs", "outputs")
    @classmethod
    def text_lists_nonempty(cls, value: list[str], info: Any) -> list[str]:
        return _nonempty_items(value, str(info.field_name))


class AutomationRetryPolicy(SpecialistStrict):
    max_retries: int = Field(ge=0, le=5)
    timeout_seconds: int = Field(ge=1, le=3600)
    stop_on_failure: bool = True
    alert_on_failure: bool = True


class AutomationDesignResult(SpecialistResultStrict):
    summary: str = Field(min_length=1, max_length=1500)
    process_name: str = Field(min_length=1, max_length=160)
    trigger: AutomationTrigger
    steps: list[AutomationStep] = Field(min_length=1, max_length=8)
    approval_gates: list[str] = Field(min_length=1, max_length=8)
    retry_policy: AutomationRetryPolicy
    guardrails: list[str] = Field(min_length=1, max_length=8)
    error_handling: list[str] = Field(min_length=1, max_length=8)
    assumptions: list[str] = Field(min_length=1, max_length=8)
    limitations: list[str] = Field(min_length=1, max_length=8)
    next_steps: list[str] = Field(min_length=1, max_length=8)

    @field_validator(
        "approval_gates",
        "guardrails",
        "error_handling",
        "assumptions",
        "limitations",
        "next_steps",
    )
    @classmethod
    def text_lists_nonempty(cls, value: list[str], info: Any) -> list[str]:
        return _nonempty_items(value, str(info.field_name))


class TechnologyImplementationChange(SpecialistStrict):
    path: str = Field(min_length=1, max_length=500)
    change_summary: str = Field(min_length=1, max_length=1000)


class TechnologyTestOutcome(SpecialistStrict):
    paths: list[str] = Field(min_length=1, max_length=8)
    outcome: Literal["passed", "failed", "not_run"]
    note: str = Field(min_length=1, max_length=1000)

    @field_validator("paths")
    @classmethod
    def paths_nonempty(cls, value: list[str]) -> list[str]:
        return _nonempty_items(value, "paths")


class TechnologyImplementationResult(SpecialistResultStrict):
    summary: str = Field(min_length=1, max_length=1500)
    approach: str = Field(min_length=1, max_length=2000)
    changes: list[TechnologyImplementationChange] = Field(min_length=1, max_length=30)
    tests: list[TechnologyTestOutcome] = Field(min_length=1, max_length=20)
    limitations: list[str] = Field(default_factory=list, max_length=10)
    next_steps: list[str] = Field(default_factory=list, max_length=10)
    requires_human_approval: bool = True

    @field_validator("limitations", "next_steps")
    @classmethod
    def text_lists_nonempty(cls, value: list[str], info: Any) -> list[str]:
        return _nonempty_items(value, str(info.field_name))


class TechnologyQaCheck(SpecialistStrict):
    name: str = Field(min_length=1, max_length=160)
    method: Literal["tests.run", "repo.read", "git.diff", "other"]
    outcome: Literal["passed", "failed", "not_run"]
    detail: str = Field(min_length=1, max_length=1500)


class TechnologyQaResult(SpecialistResultStrict):
    summary: str = Field(min_length=1, max_length=1500)
    verdict: Literal["pass", "fail"]
    checks: list[TechnologyQaCheck] = Field(min_length=1, max_length=20)
    blocking_issues: list[str] = Field(default_factory=list, max_length=10)
    limitations: list[str] = Field(default_factory=list, max_length=10)
    requires_human_approval: bool = True

    @field_validator("blocking_issues", "limitations")
    @classmethod
    def text_lists_nonempty(cls, value: list[str], info: Any) -> list[str]:
        return _nonempty_items(value, str(info.field_name))

    @model_validator(mode="after")
    def pass_has_no_blockers(self) -> TechnologyQaResult:
        if self.verdict == "pass" and self.blocking_issues:
            raise ValueError("passing QA cannot have blocking issues")
        if self.verdict == "pass" and not self.requires_human_approval:
            raise ValueError("passing QA must still require human approval")
        return self


class QualityDimension(SpecialistStrict):
    name: str = Field(min_length=1, max_length=80)
    score: int = Field(ge=0, le=100)
    comment: str = Field(min_length=1, max_length=600)


class QualityReviewResult(SpecialistResultStrict):
    verdict: QualityVerdict
    overall_score: int = Field(ge=0, le=100)
    dimensions: list[QualityDimension] = Field(min_length=3, max_length=6)
    blocking_issues: list[str] = Field(default_factory=list, max_length=10)
    improvement_suggestions: list[str] = Field(default_factory=list, max_length=10)
    rationale: str = Field(min_length=1, max_length=2000)
    requires_human_approval: bool = True

    @field_validator("blocking_issues", "improvement_suggestions")
    @classmethod
    def text_lists_nonempty(cls, value: list[str], info: Any) -> list[str]:
        return _nonempty_items(value, str(info.field_name))

    @model_validator(mode="after")
    def passed_review_has_no_blockers(self) -> QualityReviewResult:
        if len({dimension.name for dimension in self.dimensions}) != len(self.dimensions):
            raise ValueError("quality dimension names must be unique")
        if self.verdict == "pass" and self.blocking_issues:
            raise ValueError("a passing review cannot have blocking issues")
        if self.verdict == "pass" and not self.requires_human_approval:
            raise ValueError("a passing review must still require human approval")
        return self


class SpecialistRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    specialist_slug: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{1,79}$")


class SpecialistInfo(BaseModel):
    slug: str
    name: str
    kind: str
    department_code: str
    output_type: str
    description: str


class SpecialistCatalogResponse(BaseModel):
    items: list[SpecialistInfo]


class OutputRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    task_id: UUID
    agent_id: UUID | None
    title: str
    output_type: str
    content: str | None
    file_uri: str | None
    mime_type: str | None
    size_bytes: int | None
    checksum_sha256: str | None
    version: int
    is_final: bool
    extra_data: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class SpecialistRunResponse(BaseModel):
    task: TaskRead
    specialist: SpecialistInfo
    output: OutputRead
    result: dict[str, Any]
    model_call: ModelCallRead


class QualityReviewResponse(BaseModel):
    task: TaskRead
    review: QualityReviewResult
    model_call: ModelCallRead
