"""Universal Study Assistant and Study Tools API endpoints."""

from datetime import datetime, timezone
from pathlib import Path
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.agents.study_agent import universal_study_agent
from app.agents.study_tools_agent import study_tools_agent
from app.api.lab import _read_validated_upload
from app.config import get_settings
from app.database.connection import get_db
from app.database.models import StudyRecord
from app.schemas.study import (
    ExplainRequest,
    FlashcardsRequest,
    ImportantQuestionsRequest,
    NotesGeneratorRequest,
    PracticeAttemptRequest,
    QuizRequest,
    StudyDoubtOut,
    StudyRecordOut,
    StudyRecordSummary,
    StudyRecordUpdate,
    VerifyAnswerRequest,
)
from app.services.language_service import parse_language_config
from app.services.pdf_service import generate_study_pdf

router = APIRouter(prefix="/api/study", tags=["Universal Study"])


@router.post("/process", response_model=StudyRecordOut, status_code=status.HTTP_201_CREATED)
async def process_study_material(
    file: UploadFile | None = File(default=None),
    notes: str = Form(default=""),
    source_type: str = Form(default="text"),
    title_hint: str = Form(default=""),
    language_json: str = Form(default=""),
    db: Session = Depends(get_db),
):
    """Run the 10-step Universal Study pipeline on an uploaded image, PDF, or typed text."""
    attachments, filename, mime = await _read_validated_upload(file)
    if not attachments and not notes.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Upload an image/PDF or enter study notes/questions to process.",
        )

    detected_source = source_type
    if mime == "application/pdf":
        detected_source = "pdf"
    elif mime and mime.startswith("image/"):
        detected_source = "image"

    lang = parse_language_config(language_json)
    record = universal_study_agent.process_material(
        db=db,
        source_type=detected_source,
        notes_text=notes,
        attachments=attachments or None,
        filename=filename,
        mime_type=mime,
        language=lang,
        title_hint=title_hint.strip() or None,
    )
    return record


@router.get("", response_model=list[StudyRecordSummary])
def list_study_records(db: Session = Depends(get_db)):
    """List saved Universal Study records."""
    rows = db.query(StudyRecord).order_by(desc(StudyRecord.updated_at), desc(StudyRecord.id)).all()
    return [
        StudyRecordSummary(
            id=r.id,
            title=r.title,
            subject=r.subject,
            topic=r.topic,
            source_type=r.source_type,
            detected_workflow=r.detected_workflow,
            questions_count=len(r.detected_questions or []),
            created_at=r.created_at,
            updated_at=r.updated_at,
        )
        for r in rows
    ]


@router.get("/reports/{filename}")
def download_study_pdf(filename: str):
    """Safely download a generated Study PDF confined to the reports directory."""
    settings = get_settings()
    reports_root = settings.reports_dir.resolve()
    safe_name = Path(filename).name
    resolved = (reports_root / safe_name).resolve()

    if not str(resolved).startswith(str(reports_root)):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid report path.")
    if not resolved.exists() or not resolved.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Study PDF not found.")

    return FileResponse(path=str(resolved), media_type="application/pdf", filename=resolved.name)


# --- Universal Study Tools ---


@router.post("/tools/explain")
def smart_explanation_tool(payload: ExplainRequest, db: Session = Depends(get_db)):
    return study_tools_agent.smart_explain(
        db=db,
        topic_or_concept=payload.topic_or_concept,
        subject=payload.subject,
        study_record_id=payload.study_record_id,
        language=payload.language,
    )


@router.post("/tools/notes")
def notes_generator_tool(payload: NotesGeneratorRequest, db: Session = Depends(get_db)):
    try:
        return study_tools_agent.generate_notes(
            db=db,
            study_record_id=payload.study_record_id,
            content=payload.content,
            subject=payload.subject,
            language=payload.language,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/tools/important-questions")
def important_questions_tool(payload: ImportantQuestionsRequest, db: Session = Depends(get_db)):
    try:
        return study_tools_agent.generate_important_questions(
            db=db,
            study_record_id=payload.study_record_id,
            content=payload.content,
            count=payload.count,
            language=payload.language,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/tools/quiz")
def ai_quiz_tool(payload: QuizRequest, db: Session = Depends(get_db)):
    try:
        return study_tools_agent.generate_quiz(
            db=db,
            study_record_id=payload.study_record_id,
            content=payload.content,
            count=payload.count,
            difficulty=payload.difficulty,
            language=payload.language,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/tools/flashcards")
def flashcards_tool(payload: FlashcardsRequest, db: Session = Depends(get_db)):
    try:
        return study_tools_agent.generate_flashcards(
            db=db,
            study_record_id=payload.study_record_id,
            content=payload.content,
            count=payload.count,
            language=payload.language,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/tools/verify-answer")
def verify_answer_tool(payload: VerifyAnswerRequest):
    return study_tools_agent.verify_answer(
        question=payload.question,
        student_answer=payload.student_answer,
        subject=payload.subject,
        language=payload.language,
    )


@router.post("/tools/practice", response_model=StudyDoubtOut)
def practice_mode_tool(payload: PracticeAttemptRequest, db: Session = Depends(get_db)):
    return study_tools_agent.evaluate_practice(
        db=db,
        question=payload.question,
        student_attempt=payload.student_attempt,
        subject=payload.subject,
        study_record_id=payload.study_record_id,
        language=payload.language,
    )


@router.post("/tools/doubt", response_model=StudyDoubtOut)
async def ai_doubt_solver_tool(
    question: str = Form(...),
    study_record_id: int | None = Form(default=None),
    language_json: str = Form(default=""),
    file: UploadFile | None = File(default=None),
    db: Session = Depends(get_db),
):
    attachments, _filename, _mime = await _read_validated_upload(file)
    if not question.strip():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Please enter a question or doubt.")
    lang = parse_language_config(language_json)
    return study_tools_agent.solve_doubt(
        db=db,
        question=question,
        study_record_id=study_record_id,
        attachments=attachments or None,
        mode="doubt",
        language=lang,
    )


@router.post("/pdf/ask", response_model=StudyDoubtOut)
async def pdf_study_assistant_tool(
    question: str = Form(...),
    study_record_id: int | None = Form(default=None),
    language_json: str = Form(default=""),
    file: UploadFile | None = File(default=None),
    db: Session = Depends(get_db),
):
    attachments, _filename, mime = await _read_validated_upload(file)
    if attachments and mime != "application/pdf":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="PDF Study Assistant expects an uploaded PDF file or an existing study_record_id.",
        )
    if not attachments and not study_record_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Upload a PDF document or select a saved PDF study record.",
        )
    lang = parse_language_config(language_json)
    return study_tools_agent.solve_doubt(
        db=db,
        question=question,
        study_record_id=study_record_id,
        attachments=attachments or None,
        mode="pdf_qa",
        language=lang,
    )


# --- Individual Study Record Operations ---


@router.get("/{study_id}", response_model=StudyRecordOut)
def get_study_record(study_id: int, db: Session = Depends(get_db)):
    record = db.get(StudyRecord, study_id)
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Study record #{study_id} not found.")
    return record


@router.patch("/{study_id}", response_model=StudyRecordOut)
def update_study_record(study_id: int, payload: StudyRecordUpdate, db: Session = Depends(get_db)):
    """Save user edits to reviewed study results."""
    record = db.get(StudyRecord, study_id)
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Study record #{study_id} not found.")

    if payload.title is not None:
        record.title = payload.title.strip()
    if payload.subject is not None:
        record.subject = payload.subject.strip()
    if payload.topic is not None:
        record.topic = payload.topic.strip()
    if payload.final_corrected_notes is not None:
        record.final_corrected_notes = payload.final_corrected_notes
    if payload.detected_questions is not None:
        record.detected_questions = payload.detected_questions

    db.add(record)
    db.commit()
    db.refresh(record)
    return record


@router.delete("/{study_id}")
def delete_study_record(study_id: int, db: Session = Depends(get_db)):
    record = db.get(StudyRecord, study_id)
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Study record #{study_id} not found.")
    db.delete(record)
    db.commit()
    return {"deleted": True, "study_id": study_id}


@router.post("/{study_id}/export-pdf")
def export_study_record_pdf(study_id: int, db: Session = Depends(get_db)):
    """Generate a downloadable ReportLab PDF for a StudyRecord."""
    record = db.get(StudyRecord, study_id)
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Study record #{study_id} not found.")

    slug = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"study_record_{record.id}_{slug}.pdf"
    payload = {
        "id": record.id,
        "title": record.title,
        "subject": record.subject,
        "topic": record.topic,
        "detected_workflow": record.detected_workflow,
        "detected_questions": record.detected_questions,
        "detected_mistakes": record.detected_mistakes,
        "unclear_segments": record.unclear_segments,
        "final_corrected_notes": record.final_corrected_notes,
        "extracted_original_text": record.extracted_original_text,
    }
    pdf_path = generate_study_pdf(payload, filename)
    return {
        "filename": pdf_path.name,
        "download_url": f"/api/study/reports/{pdf_path.name}",
    }
