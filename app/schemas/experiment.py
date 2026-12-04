"""Pydantic schemas for experiments, questions, and structured documentation."""

from datetime import datetime
from typing import Any
from pydantic import BaseModel, ConfigDict, Field


class QuantityItem(BaseModel):
    """Structured measurement with explicit value, unit, and confirmation provenance."""

    item: str = Field(..., min_length=1)
    value: float | str | None = None
    unit: str | None = None
    raw_text: str | None = None
    trial: str | None = None
    confirmed: bool = True
    inferred: bool = False
    ambiguous: bool = False
    notes: str | None = None


class MaterialOrEquipmentItem(BaseModel):
    """Structured material or equipment record."""

    name: str = Field(..., min_length=1)
    specification: str | None = None
    confirmed: bool = True
    inferred: bool = False


class ExperimentQuestionOut(BaseModel):
    """Clarification question returned by API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    experiment_id: int
    question: str
    related_field: str
    severity: str
    status: str
    user_answer: str | None = None
    created_at: datetime
    answered_at: datetime | None = None


class ExperimentCreate(BaseModel):
    """Payload to create a new experiment record directly."""

    title: str = Field(..., min_length=1, max_length=255)
    category: str | None = Field(default=None, max_length=120)
    objective: str | None = None
    materials: list[Any] = Field(default_factory=list)
    equipment: list[Any] = Field(default_factory=list)
    quantities: list[Any] = Field(default_factory=list)
    conditions: dict[str, Any] = Field(default_factory=dict)
    experiment_date: str | None = None
    procedure: list[str] = Field(default_factory=list)
    observations: list[str] = Field(default_factory=list)
    results: list[str] = Field(default_factory=list)
    original_notes: str = Field(default="")
    safety_notes: list[str] = Field(default_factory=list)


class ExperimentUpdate(BaseModel):
    """Payload to patch confirmed experiment fields (original_notes is never overwritten)."""

    title: str | None = Field(default=None, min_length=1, max_length=255)
    category: str | None = Field(default=None, max_length=120)
    objective: str | None = None
    materials: list[Any] | None = None
    equipment: list[Any] | None = None
    quantities: list[Any] | None = None
    conditions: dict[str, Any] | None = None
    experiment_date: str | None = None
    procedure: list[str] | None = None
    observations: list[str] | None = None
    results: list[str] | None = None
    safety_notes: list[str] | None = None
    status: str | None = None
    correction_note: str | None = None


class ExperimentOut(BaseModel):
    """Complete experiment response model."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    category: str | None = None
    objective: str | None = None
    materials: list[Any]
    equipment: list[Any]
    quantities: list[Any]
    conditions: dict[str, Any]
    experiment_date: str | None = None
    procedure: list[Any]
    observations: list[Any]
    results: list[Any]
    original_notes: str
    confirmed_corrections: list[Any]
    safety_notes: list[Any]
    inferred_notes: list[Any]
    completeness_score: float
    status: str
    created_at: datetime
    updated_at: datetime
    questions: list[ExperimentQuestionOut] = Field(default_factory=list)


class ExperimentSummary(BaseModel):
    """Lightweight summary for list views."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    category: str | None = None
    objective: str | None = None
    completeness_score: float
    status: str
    unanswered_questions_count: int = 0
    created_at: datetime
    updated_at: datetime
