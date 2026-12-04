"""Pydantic schemas for experiment reports."""

from datetime import datetime
from typing import Any
from pydantic import BaseModel, ConfigDict, Field


class ReportCreateRequest(BaseModel):
    """Request to generate an experiment report."""

    report_type: str = Field(default="pdf", pattern="^(pdf|json|both)$")


class ReportOut(BaseModel):
    """Stored report metadata."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    experiment_id: int
    file_path: str
    report_type: str
    completeness_score: float
    created_at: datetime
    download_url: str | None = None


class ReportGeneratedResponse(BaseModel):
    """Response returned when generating a report."""

    report: ReportOut
    json_report: dict[str, Any] = Field(default_factory=dict)
    missing_information_warnings: list[str] = Field(default_factory=list)
