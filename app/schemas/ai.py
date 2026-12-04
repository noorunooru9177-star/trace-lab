"""Pydantic schemas for AI analysis, follow-ups, chat, memory, and comparisons."""

from datetime import datetime
from typing import Any
from pydantic import BaseModel, ConfigDict, Field

from app.schemas.experiment import ExperimentOut, ExperimentQuestionOut


class AnalyzeNotesRequest(BaseModel):
    """Raw laboratory notes submission for Gemini analysis."""

    notes: str = Field(..., min_length=3, max_length=15000)
    session_id: str | None = Field(default=None, max_length=120)
    experiment_id: int | None = Field(
        default=None,
        description="Optional existing experiment ID to update instead of creating a new one.",
    )
    title_hint: str | None = Field(default=None, max_length=255)


class GapItem(BaseModel):
    """Single missing, incomplete, ambiguous, or conflicting field."""

    field: str
    issue_type: str = Field(description="missing | incomplete | ambiguous | missing_unit | conflict | unclear_step")
    severity: str = Field(description="critical | recommended | clarification")
    description: str
    suggested_question: str


class GapAnalysisResult(BaseModel):
    """Structured gap detection output."""

    experiment_id: int
    completeness_score: float
    documented_fields: list[str]
    missing_fields: list[str]
    gaps: list[GapItem]
    unanswered_questions: list[ExperimentQuestionOut] = Field(default_factory=list)


class AnalyzeNotesResponse(BaseModel):
    """Response from AI note analysis."""

    session_id: str
    experiment: ExperimentOut
    gap_analysis: GapAnalysisResult
    next_questions: list[str]
    assistant_summary: str
    safety_reminders: list[str] = Field(default_factory=list)
    tool_calls_executed: list[str] = Field(default_factory=list)


class FollowUpRequest(BaseModel):
    """User response to an outstanding clarification question or multi-turn update."""

    experiment_id: int
    answer: str = Field(..., min_length=1, max_length=8000)
    question_id: int | None = None
    session_id: str | None = Field(default=None, max_length=120)


class FollowUpResponse(BaseModel):
    """Updated experiment and remaining questions after follow-up."""

    session_id: str
    experiment: ExperimentOut
    updated_fields: list[str]
    answered_question_ids: list[int]
    remaining_questions: list[ExperimentQuestionOut]
    assistant_reply: str
    safety_reminders: list[str] = Field(default_factory=list)
    tool_calls_executed: list[str] = Field(default_factory=list)


class ChatRequest(BaseModel):
    """Natural-language conversation with the TraceLab agent."""

    message: str = Field(..., min_length=1, max_length=8000)
    session_id: str = Field(default="default-session", max_length=120)
    experiment_id: int | None = None


class ChatResponse(BaseModel):
    """Agent reply with provenance, uncertainty, and tool trace."""

    session_id: str
    experiment_id: int | None = None
    reply: str
    recorded_facts: list[str] = Field(default_factory=list)
    hypotheses_or_suggestions: list[str] = Field(default_factory=list)
    uncertainty_notes: list[str] = Field(default_factory=list)
    safety_reminders: list[str] = Field(default_factory=list)
    tool_calls_executed: list[str] = Field(default_factory=list)
    referenced_experiment_ids: list[int] = Field(default_factory=list)


class MemorySearchRequest(BaseModel):
    """Natural-language query across persistent experiment memory."""

    query: str = Field(..., min_length=1, max_length=1000)
    limit: int = Field(default=10, ge=1, le=50)


class ConversationMessageOut(BaseModel):
    """Stored conversation message."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    session_id: str
    experiment_id: int | None = None
    role: str
    message: str
    metadata_json: dict[str, Any] | None = None
    timestamp: datetime


class MemorySearchResponse(BaseModel):
    """Persistent memory search results + grounded synthesis."""

    query: str
    answer: str
    matched_experiments: list[ExperimentOut]
    citations: list[str] = Field(default_factory=list)


class ExperimentMemoryResponse(BaseModel):
    """Full persistent memory view for an experiment."""

    experiment: ExperimentOut
    conversations: list[ConversationMessageOut]
    unanswered_questions: list[ExperimentQuestionOut]
    answered_questions: list[ExperimentQuestionOut]


class ReproducibilityEvaluation(BaseModel):
    """Documentation reproducibility assessment."""

    experiment_id: int
    completeness_percentage: float
    reproducibility_rating: str
    documented_fields: list[str]
    missing_fields: list[str]
    ambiguous_fields: list[str]
    unresolved_questions: list[str]
    reproducibility_concerns: list[str]
    suggested_improvements: list[str]
    assessment_disclaimer: str = (
        "This is a documentation completeness and clarity assessment only, "
        "not a guarantee of scientific reproducibility or experimental validity."
    )


class CompareExperimentsRequest(BaseModel):
    """Compare two stored experiments."""

    experiment_id_a: int
    experiment_id_b: int


class CompareExperimentsResponse(BaseModel):
    """Structured comparison between two stored experiments."""

    experiment_a_id: int
    experiment_a_title: str
    experiment_b_id: int
    experiment_b_title: str
    summary: str
    similarities: list[str]
    differences: list[str]
    measurement_comparison: list[dict[str, Any]]
    missing_info_comparison: dict[str, list[str]]
    scientific_notes: list[str]
