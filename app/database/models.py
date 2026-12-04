"""SQLAlchemy ORM models for TraceLab persistent memory."""

from datetime import datetime, timezone
from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base


def utcnow() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class Experiment(Base):
    """Persistent structured experiment record."""

    __tablename__ = "experiments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    category: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    objective: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Structured fields stored as JSON arrays/objects with explicit provenance
    materials: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    equipment: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    quantities: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    conditions: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    experiment_date: Mapped[str | None] = mapped_column(String(120), nullable=True)
    procedure: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    observations: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    results: Mapped[list] = mapped_column(JSON, default=list, nullable=False)

    # Immutable original raw notes + confirmed audit trail + safety reminders
    original_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    confirmed_corrections: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    safety_notes: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    inferred_notes: Mapped[list] = mapped_column(JSON, default=list, nullable=False)

    completeness_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="needs_clarification", nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    questions: Mapped[list["ExperimentQuestion"]] = relationship(
        "ExperimentQuestion",
        back_populates="experiment",
        cascade="all, delete-orphan",
        order_by="ExperimentQuestion.id",
    )
    conversations: Mapped[list["Conversation"]] = relationship(
        "Conversation",
        back_populates="experiment",
        cascade="all, delete-orphan",
        order_by="Conversation.id",
    )
    reports: Mapped[list["Report"]] = relationship(
        "Report",
        back_populates="experiment",
        cascade="all, delete-orphan",
        order_by="Report.id.desc()",
    )


class ExperimentQuestion(Base):
    """Outstanding or answered clarification question for an experiment."""

    __tablename__ = "experiment_questions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    experiment_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("experiments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question: Mapped[str] = mapped_column(Text, nullable=False)
    related_field: Mapped[str] = mapped_column(String(80), nullable=False, default="other")
    severity: Mapped[str] = mapped_column(String(40), nullable=False, default="critical")
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="unanswered", index=True)
    user_answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    experiment: Mapped["Experiment"] = relationship("Experiment", back_populates="questions")


class Conversation(Base):
    """Multi-turn conversation history bound to a session and optional experiment."""

    __tablename__ = "conversations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    session_id: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    experiment_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("experiments.id", ondelete="CASCADE"), nullable=True, index=True
    )
    role: Mapped[str] = mapped_column(String(30), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    metadata_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    experiment: Mapped["Experiment | None"] = relationship("Experiment", back_populates="conversations")


class Report(Base):
    """Generated PDF or JSON experiment documentation report."""

    __tablename__ = "reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    experiment_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("experiments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    report_type: Mapped[str] = mapped_column(String(30), nullable=False, default="pdf")
    completeness_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    experiment: Mapped["Experiment"] = relationship("Experiment", back_populates="reports")


class LabScan(Base):
    """Persisted handwritten or photographed laboratory notebook scan."""

    __tablename__ = "lab_scans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    experiment_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("experiments.id", ondelete="SET NULL"), nullable=True, index=True
    )
    filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    mime_type: Mapped[str | None] = mapped_column(String(120), nullable=True)
    extracted_original_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    corrected_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    spelling_grammar_errors: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    unclear_handwriting_flags: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    terminology_issues: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    language_settings: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class StudyRecord(Base):
    """Persistent Universal Study Assistant record across any academic subject."""

    __tablename__ = "study_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    source_type: Mapped[str] = mapped_column(String(40), nullable=False, default="text")
    source_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source_mime_type: Mapped[str | None] = mapped_column(String(120), nullable=True)

    extracted_original_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    subject: Mapped[str] = mapped_column(String(120), nullable=False, default="General", index=True)
    topic: Mapped[str] = mapped_column(String(255), nullable=False, default="General Study")
    detected_workflow: Mapped[str] = mapped_column(String(40), nullable=False, default="study_notes")

    detected_questions: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    detected_mistakes: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    unclear_segments: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    final_corrected_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")

    summary_notes: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    important_questions: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    quiz_questions: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    flashcards: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    language_settings: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    doubts: Mapped[list["StudyDoubt"]] = relationship(
        "StudyDoubt",
        back_populates="study_record",
        cascade="all, delete-orphan",
        order_by="StudyDoubt.id",
    )


class StudyDoubt(Base):
    """Persisted follow-up doubts, PDF Q&A turns, and Practice Mode attempts."""

    __tablename__ = "study_doubts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    study_record_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("study_records.id", ondelete="CASCADE"), nullable=True, index=True
    )
    mode: Mapped[str] = mapped_column(String(40), nullable=False, default="doubt")
    user_input: Mapped[str] = mapped_column(Text, nullable=False)
    ai_response: Mapped[str] = mapped_column(Text, nullable=False)
    is_correct: Mapped[bool | None] = mapped_column(nullable=True)
    feedback_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    study_record: Mapped["StudyRecord | None"] = relationship("StudyRecord", back_populates="doubts")
