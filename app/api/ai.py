"""AI analysis, multi-turn follow-up, and tool-enabled chat endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.agents.orchestrator import orchestrator
from app.database.connection import get_db
from app.schemas.ai import (
    AnalyzeNotesRequest,
    AnalyzeNotesResponse,
    ChatRequest,
    ChatResponse,
    FollowUpRequest,
    FollowUpResponse,
)

router = APIRouter(prefix="/api/ai", tags=["AI Agent"])


@router.post("/analyze", response_model=AnalyzeNotesResponse, status_code=status.HTTP_200_OK)
def analyze_notes(payload: AnalyzeNotesRequest, db: Session = Depends(get_db)):
    """Analyze raw laboratory notes using Gemini, detect gaps, and persist the experiment."""
    try:
        return orchestrator.analyze_notes(
            db=db,
            notes=payload.notes,
            session_id=payload.session_id,
            experiment_id=payload.experiment_id,
            title_hint=payload.title_hint,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/follow-up", response_model=FollowUpResponse, status_code=status.HTTP_200_OK)
def submit_follow_up(payload: FollowUpRequest, db: Session = Depends(get_db)):
    """Submit an answer to a clarification question and update the existing experiment."""
    try:
        return orchestrator.process_follow_up(
            db=db,
            experiment_id=payload.experiment_id,
            answer=payload.answer,
            question_id=payload.question_id,
            session_id=payload.session_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/chat", response_model=ChatResponse, status_code=status.HTTP_200_OK)
def chat_with_agent(payload: ChatRequest, db: Session = Depends(get_db)):
    """Conduct natural-language conversation with the Gemini-powered TraceLab agent."""
    return orchestrator.chat(
        db=db,
        message=payload.message,
        session_id=payload.session_id,
        experiment_id=payload.experiment_id,
    )
