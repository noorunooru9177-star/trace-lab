"""Experiment CRUD endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import Experiment
from app.schemas.experiment import (
    ExperimentCreate,
    ExperimentOut,
    ExperimentSummary,
    ExperimentUpdate,
)
from app.services.completeness_service import detect_safety_hazards, evaluate_completeness
from app.tools.experiment_tools import update_experiment_tool

router = APIRouter(prefix="/api/experiments", tags=["Experiments"])


@router.post("", response_model=ExperimentOut, status_code=status.HTTP_201_CREATED)
def create_experiment(payload: ExperimentCreate, db: Session = Depends(get_db)):
    """Create a new persistent experiment record."""
    combined_text = " ".join(filter(None, [payload.title, payload.objective or "", payload.original_notes]))
    auto_safety = detect_safety_hazards(combined_text)
    merged_safety = list(dict.fromkeys([*payload.safety_notes, *auto_safety]))

    exp = Experiment(
        title=payload.title.strip(),
        category=payload.category,
        objective=payload.objective,
        materials=payload.materials,
        equipment=payload.equipment,
        quantities=payload.quantities,
        conditions=payload.conditions,
        experiment_date=payload.experiment_date,
        procedure=payload.procedure,
        observations=payload.observations,
        results=payload.results,
        original_notes=payload.original_notes,
        safety_notes=merged_safety,
    )
    comp = evaluate_completeness(exp)
    exp.completeness_score = comp["completeness_score"]
    exp.status = "documented" if comp["completeness_score"] >= 85.0 and not comp["gaps"] else "needs_clarification"

    db.add(exp)
    db.commit()
    db.refresh(exp)
    return exp


@router.get("", response_model=list[ExperimentSummary])
def list_experiments(db: Session = Depends(get_db)):
    """List all saved experiments ordered by most recently updated."""
    experiments = db.query(Experiment).order_by(desc(Experiment.updated_at), desc(Experiment.id)).all()
    summaries: list[ExperimentSummary] = []
    for exp in experiments:
        unanswered = sum(1 for q in (exp.questions or []) if q.status == "unanswered")
        summaries.append(
            ExperimentSummary(
                id=exp.id,
                title=exp.title,
                category=exp.category,
                objective=exp.objective,
                completeness_score=exp.completeness_score,
                status=exp.status,
                unanswered_questions_count=unanswered,
                created_at=exp.created_at,
                updated_at=exp.updated_at,
            )
        )
    return summaries


@router.get("/{experiment_id}", response_model=ExperimentOut)
def get_experiment(experiment_id: int, db: Session = Depends(get_db)):
    """Retrieve a single experiment with all structured fields and questions."""
    exp = db.get(Experiment, experiment_id)
    if not exp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Experiment #{experiment_id} not found.")
    return exp


@router.patch("/{experiment_id}", response_model=ExperimentOut)
def update_experiment(experiment_id: int, payload: ExperimentUpdate, db: Session = Depends(get_db)):
    """Update confirmed fields on an existing experiment (original_notes remain immutable)."""
    exp = db.get(Experiment, experiment_id)
    if not exp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Experiment #{experiment_id} not found.")

    update_experiment_tool(
        db=db,
        experiment_id=experiment_id,
        title=payload.title,
        category=payload.category,
        objective=payload.objective,
        materials=payload.materials,
        equipment=payload.equipment,
        quantities=payload.quantities,
        conditions=payload.conditions,
        experiment_date=payload.experiment_date,
        procedure=payload.procedure,
        observations=payload.observations,
        results=payload.results,
        safety_notes=payload.safety_notes,
        correction_note=payload.correction_note,
    )
    if payload.status is not None:
        exp = db.get(Experiment, experiment_id)
        if exp:
            exp.status = payload.status
            db.add(exp)
            db.commit()

    updated = db.get(Experiment, experiment_id)
    return updated


@router.delete("/{experiment_id}", status_code=status.HTTP_200_OK)
def delete_experiment(experiment_id: int, db: Session = Depends(get_db)):
    """Delete an experiment and its associated questions, conversations, and report metadata."""
    exp = db.get(Experiment, experiment_id)
    if not exp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Experiment #{experiment_id} not found.")
    db.delete(exp)
    db.commit()
    return {"deleted": True, "experiment_id": experiment_id}
