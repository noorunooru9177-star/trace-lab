"""Persistent memory search and retrieval endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.agents.memory_agent import memory_agent
from app.database.connection import get_db
from app.database.models import Conversation, Experiment
from app.schemas.ai import ExperimentMemoryResponse, MemorySearchRequest, MemorySearchResponse

router = APIRouter(prefix="/api/memory", tags=["Memory"])


@router.post("/search", response_model=MemorySearchResponse)
def search_memory(payload: MemorySearchRequest, db: Session = Depends(get_db)):
    """Search saved experiments using natural-language queries and return grounded answers."""
    return memory_agent.search_memory(db=db, query=payload.query, limit=payload.limit)


@router.get("/{experiment_id}", response_model=ExperimentMemoryResponse)
def get_experiment_memory(experiment_id: int, db: Session = Depends(get_db)):
    """Retrieve complete persistent memory (record, questions, and conversation history) for an experiment."""
    exp = db.get(Experiment, experiment_id)
    if not exp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Experiment #{experiment_id} not found.")

    conversations = (
        db.query(Conversation)
        .filter(Conversation.experiment_id == experiment_id)
        .order_by(Conversation.id.asc())
        .all()
    )
    unanswered = [q for q in exp.questions if q.status == "unanswered"]
    answered = [q for q in exp.questions if q.status == "answered"]
    return {
        "experiment": exp,
        "conversations": conversations,
        "unanswered_questions": unanswered,
        "answered_questions": answered,
    }
