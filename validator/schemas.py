"""Pydantic schemas used to validate LLM extraction outputs."""

from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


def normalize_list(value):
    """Accept common LLM variations for list fields before validation."""
    if value is None:
        return []
    if isinstance(value, dict):
        return [value]
    if isinstance(value, str):
        return [value]
    return value


# Extraction models validate the JSON returned by the four extraction tools.
class Decision(BaseModel):
    """One decision identified in the uploaded document."""

    decision: str
    confidence: str
    inferred: bool
    source_quote: str


class DecisionOutput(BaseModel):
    """Top-level response for the decision extraction tool."""

    decisions: List[Decision] = Field(default_factory=list)
    decisions_found: bool

    _normalize_decisions = field_validator("decisions", mode="before")(normalize_list)


class Owner(BaseModel):
    """Person or team responsible for a task."""

    name: str
    role: str
    task: str
    is_team: bool
    confidence: str
    source_quote: str


class OwnerOutput(BaseModel):
    """Top-level response for the owner extraction tool."""

    owners: List[Owner] = Field(default_factory=list)
    owners_found: bool

    _normalize_owners = field_validator("owners", mode="before")(normalize_list)


class Deadline(BaseModel):
    """Deadline, urgency, dependency, or blocker linked to a task."""

    task: str
    owner: Optional[str] = None
    date: Optional[str] = None
    urgency: str
    implicit_signal: Optional[str] = None
    blocks: Optional[str] = None
    depends_on: Optional[str] = None
    source_quote: str


class ImplicitUrgency(BaseModel):
    """Priority inferred when an exact date is not available."""

    task: str
    urgency_signal: str
    inferred_priority: str
    source_quote: str


class DeadlineOutput(BaseModel):
    """Top-level response for the deadline extraction tool."""

    deadlines: List[Deadline] = Field(default_factory=list)
    implicit_urgency: List[ImplicitUrgency] = Field(default_factory=list)
    dates_found: bool
    note: Optional[str] = None

    _normalize_deadlines = field_validator("deadlines", mode="before")(normalize_list)
    _normalize_implicit_urgency = field_validator(
        "implicit_urgency",
        mode="before",
    )(normalize_list)


class Risk(BaseModel):
    """Risk identified or inferred from the document context."""

    risk: str
    severity: Literal["HIGH", "MEDIUM", "LOW"]
    inferred_from: str
    consequence: str
    affected_tasks: List[str] = Field(default_factory=list)

    _normalize_affected_tasks = field_validator(
        "affected_tasks",
        mode="before",
    )(normalize_list)


class RiskOutput(BaseModel):
    """Top-level response for the risk extraction tool."""

    risks: List[Risk] = Field(default_factory=list)
    risks_found: bool

    _normalize_risks = field_validator("risks", mode="before")(normalize_list)


# Final action plan models are kept for structured-output compatibility.
class ActionItem(BaseModel):
    """Table-friendly action item for a final action plan."""

    owner: str = Field(..., description="Person or team responsible")
    task: str = Field(..., description="Full clear sentence describing the action")
    timing: str = Field(
        ...,
        description="Example: Immediately, This week, or Before audit",
    )
    dependencies: List[str] = Field(
        default_factory=list,
        description="What this depends on or blocks",
    )
    notes: Optional[str] = None


class KeyRisk(BaseModel):
    """Risk format used by the final structured output model."""

    severity: Literal["High", "Medium", "Low"]
    description: str = Field(..., description="Clear risk statement")
    evidence: str = Field(..., description="Quote or reference from source")
    mitigation: Optional[str] = Field(
        None,
        description="Specific mitigation only if mentioned",
    )


class ActionPlanOutput(BaseModel):
    """Structured final output model retained for future enhancements."""

    executive_summary: str = Field(
        ...,
        description="3-5 sentence self-contained context and urgency",
    )
    key_decision: str = Field(..., description="One clear main decision")
    action_plan: List[ActionItem] = Field(..., description="Action items")
    key_risks: List[KeyRisk] = Field(..., description="Focused risks")
    recommended_next_steps: List[str] = Field(
        ...,
        description="3-6 prioritized next steps",
    )
    overall_status: str = Field(
        "Decision Approved - Highest Priority",
        description="Status summary",
    )


# Legacy/support models are kept so older outputs do not break immediately.
class LegacyActionItem(BaseModel):
    """Legacy action item shape used by earlier versions of the project."""

    priority: int
    owner: str
    task: str
    deadline: Optional[str] = None
    urgency: str
    blocks: Optional[str] = None


class LegacyRiskSummary(BaseModel):
    """Legacy risk summary shape used by earlier versions of the project."""

    risk: str
    severity: str
    mitigation: str


class LegacyActionPlan(BaseModel):
    """Legacy final action plan shape used by earlier versions."""

    title: str
    main_decision: str
    action_items: List[LegacyActionItem] = Field(default_factory=list)
    risk_summary: List[LegacyRiskSummary] = Field(default_factory=list)
    missing_info: List[str] = Field(default_factory=list)
    recommendation: str


class LegacyActionPlanOutput(BaseModel):
    """Wrapper for the legacy action plan model."""

    action_plan: LegacyActionPlan
