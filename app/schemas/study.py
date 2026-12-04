"""Pydantic schemas for Lab Scanner, Universal Study Assistant, and Study Tools."""

from datetime import datetime
from typing import Any
from pydantic import BaseModel, ConfigDict, Field

from app.services.language_service import LanguageConfig


class LabScanOut(BaseModel):
    """Result from Handwritten Lab Notes Scanner."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    experiment_id: int | None = None
    filename: str | None = None
    mime_type: str | None = None
    extracted_original_text: str
    corrected_text: str
    spelling_grammar_errors: list[dict[str, Any]] = Field(default_factory=list)
    unclear_handwriting_flags: list[str] = Field(default_factory=list)
    terminology_issues: list[dict[str, Any]] = Field(default_factory=list)
    language_settings: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class StudyQuestionItem(BaseModel):
    """Single detected question + optional student answer + verification/solution."""

    id: int = 1
    question_text: str
    student_answer: str | None = None
    status: str = Field(default="solved", description="correct | incorrect | needs_review | unclear | solved")
    is_correct: bool | None = None
    step_by_step_solution: list[str] = Field(default_factory=list)
    concept_explanation: str = ""
    formulas_used: list[str] = Field(default_factory=list)
    final_answer: str = ""
    detected_mistakes: list[str] = Field(default_factory=list)
    corrected_answer: str | None = None


class StudyDoubtOut(BaseModel):
    """Follow-up doubt, PDF Q&A, or Practice Mode attempt record."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    study_record_id: int | None = None
    mode: str
    user_input: str
    ai_response: str
    is_correct: bool | None = None
    feedback_json: dict[str, Any] | None = None
    created_at: datetime


class StudyRecordOut(BaseModel):
    """Complete Universal Study Assistant result record."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    source_type: str
    source_filename: str | None = None
    source_mime_type: str | None = None
    extracted_original_text: str
    subject: str
    topic: str
    detected_workflow: str
    detected_questions: list[dict[str, Any]] = Field(default_factory=list)
    detected_mistakes: list[str] = Field(default_factory=list)
    unclear_segments: list[str] = Field(default_factory=list)
    final_corrected_notes: str
    summary_notes: dict[str, Any] = Field(default_factory=dict)
    important_questions: list[dict[str, Any]] = Field(default_factory=list)
    quiz_questions: list[dict[str, Any]] = Field(default_factory=list)
    flashcards: list[dict[str, Any]] = Field(default_factory=list)
    language_settings: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime
    doubts: list[StudyDoubtOut] = Field(default_factory=list)


class StudyRecordSummary(BaseModel):
    """Lightweight summary for Study Records sidebar."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    subject: str
    topic: str
    source_type: str
    detected_workflow: str
    questions_count: int = 0
    created_at: datetime
    updated_at: datetime


class StudyRecordUpdate(BaseModel):
    """Allow user edits to reviewed study results before saving."""

    title: str | None = Field(default=None, min_length=1, max_length=255)
    subject: str | None = Field(default=None, max_length=120)
    topic: str | None = Field(default=None, max_length=255)
    final_corrected_notes: str | None = None
    detected_questions: list[dict[str, Any]] | None = None


class ExplainRequest(BaseModel):
    topic_or_concept: str = Field(..., min_length=2, max_length=5000)
    subject: str | None = None
    study_record_id: int | None = None
    language: LanguageConfig = Field(default_factory=LanguageConfig)


class NotesGeneratorRequest(BaseModel):
    study_record_id: int | None = None
    content: str | None = Field(default=None, max_length=15000)
    subject: str | None = None
    language: LanguageConfig = Field(default_factory=LanguageConfig)


class ImportantQuestionsRequest(BaseModel):
    study_record_id: int | None = None
    content: str | None = Field(default=None, max_length=15000)
    count: int = Field(default=6, ge=1, le=15)
    language: LanguageConfig = Field(default_factory=LanguageConfig)


class QuizRequest(BaseModel):
    study_record_id: int | None = None
    content: str | None = Field(default=None, max_length=15000)
    count: int = Field(default=5, ge=1, le=15)
    difficulty: str = Field(default="medium", pattern="^(easy|medium|hard)$")
    language: LanguageConfig = Field(default_factory=LanguageConfig)


class FlashcardsRequest(BaseModel):
    study_record_id: int | None = None
    content: str | None = Field(default=None, max_length=15000)
    count: int = Field(default=8, ge=1, le=20)
    language: LanguageConfig = Field(default_factory=LanguageConfig)


class VerifyAnswerRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=4000)
    student_answer: str = Field(..., min_length=1, max_length=6000)
    subject: str | None = None
    language: LanguageConfig = Field(default_factory=LanguageConfig)


class PracticeAttemptRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=4000)
    student_attempt: str = Field(..., min_length=1, max_length=6000)
    subject: str | None = None
    study_record_id: int | None = None
    language: LanguageConfig = Field(default_factory=LanguageConfig)
